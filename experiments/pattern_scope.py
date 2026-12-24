"""Validate that a proposal stays within the selected optimization mechanism."""
import copy
import re


def scope_errors(before, after, mechanism):
    """Bound allowed edits for cache/timeout mechanisms, in addition to the workload contract."""
    if before == after:
        return []
    cache_mechanisms = {"dependency_cache", "incremental_build_cache", "dependency_cache_overhead", "environment_cache",
                        "distributed_dependency_cache", "configuration_incremental_build"}
    original, candidate = copy.deepcopy(before), copy.deepcopy(after)
    if mechanism in {"job_timeout", "history_based_timeout"}:
        if any("timeout-minutes" in job and (type(job["timeout-minutes"]) is not int or not 1 <= job["timeout-minutes"] <= 360)
               for job in candidate["jobs"].values()):
            return ["INVALID_TIMEOUT_VALUE"]
        for doc in (original, candidate):
            for job in doc["jobs"].values():
                job.pop("timeout-minutes", None)
        return [] if original == candidate else ["SELECTED_TIMEOUT_PATTERN_SCOPE_EXCEEDED"]
    if mechanism not in cache_mechanisms:
        return ["SELECTED_PATTERN_NEEDS_A_DEDICATED_CHANGE_VALIDATOR"]
    if set(original["jobs"]) != set(candidate["jobs"]):
        return ["CACHE_PATTERN_JOB_SET_CHANGED"]
    options_by_action = {
        "actions/setup-node": {"cache", "cache-dependency-path"},
        "actions/setup-python": {"cache", "cache-dependency-path"},
        "actions/setup-java": {"cache", "cache-dependency-path"},
        "actions/setup-go": {"cache", "cache-dependency-path"},
        "ruby/setup-ruby": {"bundler-cache", "cache-version"},
        "actions/cache": {"path", "key", "restore-keys", "lookup-only", "save-always"},
    }
    errors = []
    def new_cache(step):
        uses = str(step.get("uses", ""))
        values = step.get("with", {})
        paths = str(values.get("path", ""))
        too_broad = any(p.strip() in {".", "./", "**", "**/*", "/", "~", "~/", "~/*"} for p in paths.splitlines())
        sensitive = bool(re.search(r"(?:^|[/\\])(?:\.git|\.ssh|\.env|credentials)(?:$|[/\\])", paths, re.I | re.M))
        return bool(re.fullmatch(r"actions/cache(?:/restore|/save)?@(?:v[34](?:\.\d+){0,2}|[0-9a-f]{40})", uses)) and set(step) <= {"name", "id", "uses", "with"} and bool(paths) and bool(values.get("key")) and not too_broad and not sensitive
    for job_id in original["jobs"]:
        old_steps = original["jobs"][job_id].get("steps", [])
        new_steps = candidate["jobs"][job_id].get("steps", [])
        cursor = 0
        for old in old_steps:
            while cursor < len(new_steps) and new_steps[cursor].get("uses") != old.get("uses") and new_cache(new_steps[cursor]):
                cursor += 1
            if cursor >= len(new_steps):
                errors.append("CACHE_PATTERN_ORIGINAL_STEP_REMOVED:" + job_id)
                break
            new = new_steps[cursor]
            cursor += 1
            action = str(old.get("uses", "")).split("@", 1)[0]
            allowed = options_by_action.get(action, set())
            left, right = copy.deepcopy(old), copy.deepcopy(new)
            if allowed and left.get("uses") == right.get("uses"):
                for step in (left, right):
                    with_values = step.get("with", {})
                    for key in allowed:
                        with_values.pop(key, None)
                    if not with_values:
                        step.pop("with", None)
            if left != right:
                errors.append("SELECTED_CACHE_PATTERN_SCOPE_EXCEEDED:" + job_id)
        if any(not new_cache(step) for step in new_steps[cursor:]):
            errors.append("CACHE_PATTERN_NON_CACHE_STEP_ADDED:" + job_id)
        original["jobs"][job_id].pop("steps", None)
        candidate["jobs"][job_id].pop("steps", None)
    if original != candidate:
        errors.append("CACHE_PATTERN_NON_STEP_CONFIGURATION_CHANGED")
    return sorted(set(errors))

