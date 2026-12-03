# Copyright (c) 2026 Mechemsi. All rights reserved.
# Licensed under AGPLv3. See LICENSE file.
# Commercial licensing: info@mechemsi.com

"""bimetri patch (loop efficiency items 1-2): test and fix agent prompt rules."""

import inspect

from backend.worker.flow import executor
from backend.worker.flow._bimetri_agent_rules import (
    BUILD_RULES,
    FIX_RULES,
    TARGETED_IT,
    TARGETED_TEST,
    TEST_RULES,
)


class TestTestRules:
    def test_checks_each_acceptance_criterion_with_a_targeted_test(self):
        assert "her kabul kriteri için en az bir hedefli test" in TEST_RULES
        assert "kabul kriteri yoksa istenen davranışı tek kriter say" in TEST_RULES

    def test_edge_cases_go_to_the_report_not_into_tests(self):
        assert "Kriterlerin dışında test yazma" in TEST_RULES
        assert "'### Öneriler'" in TEST_RULES

    def test_leaves_the_whole_suite_to_the_ci_gate(self):
        assert "Tüm test takımını çalıştırma" in TEST_RULES
        assert "CI kapısı" in TEST_RULES
        assert TARGETED_TEST in TEST_RULES and TARGETED_IT in TEST_RULES
        assert "sh mvnw -q verify" not in TEST_RULES

    def test_targeted_commands_run_named_tests_only(self):
        assert "-Dtest='ATest,BTest'" in TARGETED_TEST
        assert "-Dsurefire.failIfNoSpecifiedTests=false" in TARGETED_TEST
        assert "-Dtest=None" in TARGETED_IT and "-Dit.test=" in TARGETED_IT

    def test_keeps_the_fixed_result_lines(self):
        for line in ("Testler geçti", "Testler kaldı", "Test edilemedi"):
            assert f"'**Sonuç:** {line}'" in TEST_RULES

    def test_executor_uses_the_module_rules(self):
        assert executor.TEST_RULES is TEST_RULES


class TestFixRules:
    def test_runs_failing_and_changed_class_tests_only(self):
        assert "Tüm test takımını çalıştırma" in FIX_RULES
        assert "başarısız testleri ve değiştirdiğin sınıfların testlerini" in FIX_RULES
        assert TARGETED_TEST in FIX_RULES and TARGETED_IT in FIX_RULES

    def test_overrides_the_agents_md_test_command(self):
        assert "AGENTS.md'den önceliklidir" in FIX_RULES

    def test_executor_uses_the_module_rules(self):
        assert executor.FIX_RULES is FIX_RULES


class TestBuildRules:
    def test_builds_from_the_root_through_the_multi_module_path(self):
        assert "repo kökünden" in BUILD_RULES
        assert "kökten derleme geçtiyse modülleri ayrıca tek tek derleme" in BUILD_RULES
        assert "`-pl <modül> -am`" in BUILD_RULES and "`:<modül>:build`" in BUILD_RULES

    def test_forbids_standalone_sub_project_builds(self):
        assert "tek başına derleme" in BUILD_RULES
        assert "`-f <dizin>/pom.xml`" in BUILD_RULES and "`cd <modül> && ...`" in BUILD_RULES

    def test_unpublished_in_repo_version_is_not_an_environment_problem(self):
        assert "dış paket deposunda henüz yoktur" in BUILD_RULES
        assert "ne ortam sorunu ne de PR kusurudur" in BUILD_RULES
        assert "'Test edilemedi' sebebi ya da inceleme bulgusu sayılmaz" in BUILD_RULES
        assert "toplu derlemeye eklenmesi gerektiğini yaz" in BUILD_RULES

    def test_rechecks_earlier_build_notes_on_the_current_commit(self):
        assert "PR yorumlarındaki" in BUILD_RULES
        assert "bu commit'te yeniden dene" in BUILD_RULES
        assert "engel ya da bulgu olarak aktarma" in BUILD_RULES

    def test_test_rules_include_build_rules(self):
        assert TEST_RULES.endswith(BUILD_RULES)
        assert "dış bağımlılık indirme" in TEST_RULES
        assert "yayınlanmamış sürümü ortam sorunu değildir" in TEST_RULES

    def test_executor_uses_the_module_rules(self):
        assert executor.BUILD_RULES is BUILD_RULES

    def test_code_fix_and_review_runs_get_build_rules(self):
        source = inspect.getsource(executor.execute_flow_prompt)
        assert source.count("prompt += BUILD_RULES") == 2  # review, code/fix; test via TEST_RULES
