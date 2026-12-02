// Copyright (c) 2026 Mechemsi. All rights reserved.
// Licensed under AGPLv3. See LICENSE file.
// Commercial licensing: info@mechemsi.com

import { describe, it, expect, vi, afterEach } from "vitest";
import type { Terminal } from "@xterm/xterm";
import { decodeOsc52, enableOsc52Clipboard, findLinks } from "../utils/terminalLinks";

function fakeTerm(rows: string[], cols: number, wrapped: number[] = []) {
  let osc: ((data: string) => boolean) | undefined;
  const term = {
    cols,
    buffer: {
      active: {
        getLine: (y: number) =>
          y >= 0 && y < rows.length
            ? { isWrapped: wrapped.includes(y), translateToString: () => rows[y] }
            : undefined,
      },
    },
    parser: {
      registerOscHandler: (_id: number, cb: (data: string) => boolean) => {
        osc = cb;
      },
    },
  };
  return { term: term as unknown as Terminal, osc: (d: string) => osc!(d) };
}

const b64 = (s: string) =>
  window.btoa(String.fromCharCode(...new window.TextEncoder().encode(s)));

describe("decodeOsc52", () => {
  it("decodes the UTF-8 payload", () => {
    expect(decodeOsc52(`c;${b64("https://x.test/ğ")}`)).toBe("https://x.test/ğ");
  });

  it("ignores clipboard read requests and bad payloads", () => {
    expect(decodeOsc52("c;?")).toBeNull();
    expect(decodeOsc52("c;%%%")).toBeNull();
    expect(decodeOsc52("nosep")).toBeNull();
  });
});

describe("enableOsc52Clipboard", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("writes tmux copies to the browser clipboard", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    const onCopy = vi.fn();
    const { term, osc } = fakeTerm([], 10);
    enableOsc52Clipboard(term, onCopy);
    expect(osc(`c;${b64("hello")}`)).toBe(true);
    await vi.waitFor(() => expect(onCopy).toHaveBeenCalledWith({ ok: true, length: 5 }));
    expect(writeText).toHaveBeenCalledWith("hello");
  });

  it("reports a refused clipboard write", async () => {
    const writeText = vi.fn().mockRejectedValue(new Error("not focused"));
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    const onCopy = vi.fn();
    const { term, osc } = fakeTerm([], 10);
    enableOsc52Clipboard(term, onCopy);
    osc(`c;${b64("hi")}`);
    await vi.waitFor(() => expect(onCopy).toHaveBeenCalledWith({ ok: false, length: 2 }));
  });
});

describe("findLinks", () => {
  // A URL hard-wrapped at 20 columns without xterm's wrap flag (as tmux redraws it).
  const rows = ["see https://a.test/x", "?redirect_uri=b&c=d", "done"];

  it("joins a URL that fills the row with the next row", () => {
    const { term } = fakeTerm(rows, 20);
    const links = findLinks(term, 1);
    expect(links).toHaveLength(1);
    expect(links[0].url).toBe("https://a.test/x?redirect_uri=b&c=d");
    expect(links[0].range).toEqual({ start: { x: 5, y: 1 }, end: { x: 19, y: 2 } });
  });

  it("finds the same full URL from its second row", () => {
    const { term } = fakeTerm(rows, 20);
    expect(findLinks(term, 2)[0].url).toBe("https://a.test/x?redirect_uri=b&c=d");
    expect(findLinks(term, 3)).toEqual([]);
  });

  it("does not join a short row", () => {
    const { term } = fakeTerm(["https://a.test", "next"], 20);
    expect(findLinks(term, 1)[0].url).toBe("https://a.test");
  });

  it("joins rows xterm marked as wrapped", () => {
    const { term } = fakeTerm(["go https://a.test/lo", "ng more"], 20, [1]);
    expect(findLinks(term, 1)[0].url).toBe("https://a.test/long");
  });
});
