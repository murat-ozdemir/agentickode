// Copyright (c) 2026 Mechemsi. All rights reserved.
// Licensed under AGPLv3. See LICENSE file.
// Commercial licensing: info@mechemsi.com

import type { IBufferLine, ILink, Terminal } from "@xterm/xterm";

/**
 * Clipboard and link support for xterm.js terminals that show tmux sessions.
 *
 * tmux (and Claude Code inside it, via `tmux load-buffer -w`) copies a selection
 * by sending OSC 52 to the outer terminal. xterm.js ignores OSC 52 unless a
 * handler is registered, so the text stayed in the tmux buffer only.
 *
 * Long URLs (OAuth login links) are hard-wrapped over several rows by the app
 * or tmux, so the rows are not marked as wrapped and the web-links addon only
 * saw the first row: clicking opened a cut URL ("Missing redirect_uri").
 */

const URL_CHAR = /[A-Za-z0-9\-._~:/?#[\]@!$&'()*+,;=%]/;
const URL_RE = /https?:\/\/[A-Za-z0-9\-._~:/?#[\]@!$&'()*+,;=%]+/g;
const MAX_ROWS = 20;

export type CopyResult = { ok: boolean; length: number };

/** Decode the base64 payload of an OSC 52 sequence as UTF-8. */
export function decodeOsc52(data: string): string | null {
  const sep = data.indexOf(";");
  if (sep < 0) return null;
  const payload = data.slice(sep + 1);
  // "?" asks the terminal to report the clipboard; never answer that.
  if (!payload || payload === "?") return null;
  try {
    const bin = window.atob(payload);
    const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
    return new window.TextDecoder().decode(bytes);
  } catch {
    return null;
  }
}

/** Write OSC 52 copies from programs in the terminal to the browser clipboard. */
export function enableOsc52Clipboard(
  term: Terminal,
  onCopy?: (result: CopyResult) => void,
): void {
  term.parser.registerOscHandler(52, (data) => {
    const text = decodeOsc52(data);
    if (text === null) return true;
    const write = navigator.clipboard?.writeText(text);
    if (!write) {
      onCopy?.({ ok: false, length: text.length });
      return true;
    }
    write.then(
      () => onCopy?.({ ok: true, length: text.length }),
      () => onCopy?.({ ok: false, length: text.length }),
    );
    return true;
  });
}

function rowText(line: IBufferLine | undefined): string {
  return line ? line.translateToString(false) : "";
}

/**
 * True when row `y` continues on row `y + 1`: either xterm marked the next row
 * as wrapped, or row `y` is filled to the last column with a URL character and
 * the next row starts with one.
 */
function continues(term: Terminal, y: number): boolean {
  const buf = term.buffer.active;
  const next = buf.getLine(y + 1);
  if (!next) return false;
  if (next.isWrapped) return true;
  const cur = rowText(buf.getLine(y));
  if (cur.length < term.cols) return false;
  const last = cur[term.cols - 1];
  const first = rowText(next)[0];
  return !!last && !!first && URL_CHAR.test(last) && URL_CHAR.test(first);
}

/** Find URLs on a row, following them across rows they were wrapped onto. */
export function findLinks(term: Terminal, bufferLineNumber: number): Array<{ url: string; range: ILink["range"] }> {
  const y = bufferLineNumber - 1;
  const cols = term.cols;
  let start = y;
  while (start > 0 && y - start < MAX_ROWS && continues(term, start - 1)) start--;
  let end = y;
  while (end - y < MAX_ROWS && continues(term, end)) end++;

  const buf = term.buffer.active;
  let text = "";
  for (let i = start; i <= end; i++) {
    const row = rowText(buf.getLine(i));
    text += i < end ? row.padEnd(cols, " ").slice(0, cols) : row;
  }

  const links: Array<{ url: string; range: ILink["range"] }> = [];
  for (const m of text.matchAll(URL_RE)) {
    const url = m[0].replace(/[.,;:!?)\]'"]+$/, "");
    const from = m.index ?? 0;
    const to = from + url.length - 1;
    const sy = start + Math.floor(from / cols);
    const ey = start + Math.floor(to / cols);
    if (sy > y || ey < y) continue;
    links.push({
      url,
      range: {
        start: { x: (from % cols) + 1, y: sy + 1 },
        end: { x: (to % cols) + 1, y: ey + 1 },
      },
    });
  }
  return links;
}

/** Make URLs clickable, including ones wrapped over several rows. */
export function registerWrappedLinks(term: Terminal): void {
  term.registerLinkProvider({
    provideLinks(bufferLineNumber, callback) {
      const found = findLinks(term, bufferLineNumber);
      if (found.length === 0) {
        callback(undefined);
        return;
      }
      callback(
        found.map(({ url, range }) => ({
          range,
          text: url,
          activate: (event) => {
            if (event.button !== 0) return;
            const win = window.open();
            if (win) {
              try {
                win.opener = null;
              } catch {
                // ignore
              }
              win.location.href = url;
            }
          },
        })),
      );
    },
  });
}

/** Clipboard (OSC 52) and wrapped-link support for a tmux-backed terminal. */
export function setupTmuxTerminal(term: Terminal, onCopy?: (result: CopyResult) => void): void {
  enableOsc52Clipboard(term, onCopy);
  registerWrappedLinks(term);
}
