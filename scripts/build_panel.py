"""Cutoff-aware report and enterprise panel assembly for questions 3 and 7."""
from __future__ import annotations

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import math
import unicodedata

import pandas as pd

from scripts import clean_stage1 as cleaning

MONEY_FIELDS = ["revenue", "assets", "liabilities", "equity", "net_profit"]
REPORT_COMPARE = [
    "employees", "equity", "liabilities", "assets", "net_profit", "revenue",
    "amount_unit", "supersedes_report_id", "published_date", "version", "report_year",
    "code_reference_date", "source_code",
]
SOURCE_META = {"source_file", "source_row", "source_id"}
TABLE_KEYS = ["registry", "profile", "financial_1", "financial_2", "crosswalk", "key_history", "indicators"]


def _is_missing(value):
    return pd.isna(value) or (isinstance(value, str) and value.strip().casefold() in cleaning.MISSING)


def _raw_text(value):
    if _is_missing(value):
        return None
    return unicodedata.normalize("NFKC", str(value)).replace("\ufeff", "").replace("\u200b", "").strip()


def _same_value(a, b):
    if pd.isna(a) and pd.isna(b):
        return True
    if pd.isna(a) or pd.isna(b):
        return False
    if isinstance(a, pd.Timestamp) or isinstance(b, pd.Timestamp):
        return pd.Timestamp(a) == pd.Timestamp(b)
    return str(a) == str(b)


def _load_clean_tables():
    cleaning.CLEAN_EXCLUSIONS.clear()
    tables = {}
    for key in TABLE_KEYS:
        with redirect_stdout(StringIO()):
            tables[key] = cleaning.clean_one(key)
    return tables


def _visible_tables(tables, cutoff):
    cutoff = pd.Timestamp(cutoff)
    visible, counts = {}, {}
    for key, df in tables.items():
        known = df["published_date"].notna()
        in_time = known & (df["published_date"] < cutoff)
        visible[key] = df.loc[in_time].copy()
        counts[key] = {
            "清洗后行数": int(len(df)),
            "公布日未知排除": int((~known).sum()),
            "公布日当天及以后排除": int((known & ~in_time).sum()),
            "截止日前可见": int(in_time.sum()),
        }
    return visible, counts


def _match_firms(df, crosswalk):
    base = df.copy().reset_index(drop=True)
    base["firm_id"] = pd.Series(pd.NA, index=base.index, dtype="string")
    base["firm_match_status"] = "zero_match"
    if base.empty or crosswalk.empty:
        return base, {"唯一匹配": 0, "零匹配": len(base), "多匹配": 0}

    xw = crosswalk[["source_code", "firm_id", "valid_from", "valid_to", "valid_to_was_blank", "valid_to_parse_failed"]].copy()
    xw["_xw_index"] = range(len(xw))
    left = base[["source_code", "code_reference_date"]].copy()
    left["_left_index"] = range(len(left))
    joined = left.merge(xw, on="source_code", how="left", suffixes=("", "_xw"))
    date = joined["code_reference_date"]
    lower_ok = joined["valid_from"].notna() & date.notna() & (joined["valid_from"] <= date)
    blank_end = joined["valid_to_was_blank"].fillna(False)
    end_ok = blank_end | (joined["valid_to"].notna() & (date < joined["valid_to"]))
    parse_ok = ~joined["valid_to_parse_failed"].fillna(False)
    matched = joined.loc[lower_ok & end_ok & parse_ok & joined["firm_id"].notna()]
    counts = matched.groupby("_left_index").size()
    unique_rows = counts[counts == 1].index
    multiple_rows = counts[counts > 1].index
    if len(unique_rows):
        chosen = matched.loc[matched["_left_index"].isin(unique_rows)].drop_duplicates("_left_index")
        base.loc[chosen["_left_index"], "firm_id"] = chosen["firm_id"].astype("string").to_numpy()
        base.loc[chosen["_left_index"], "firm_match_status"] = "unique_match"
    if len(multiple_rows):
        base.loc[list(multiple_rows), "firm_match_status"] = "multiple_match"
    stat = {
        "唯一匹配": int((base["firm_match_status"] == "unique_match").sum()),
        "零匹配": int((base["firm_match_status"] == "zero_match").sum()),
        "多匹配": int((base["firm_match_status"] == "multiple_match").sum()),
    }
    return base, stat


def _raw_finance_index():
    index = {}
    for key in ["financial_1", "financial_2"]:
        raw = cleaning.raw_read(key)
        for row in raw.to_dict("records"):
            index[(row["source_file"], int(row["source_row"]))] = row
    return index


def _copy_equivalent(rows, raw_index, fields):
    if len(rows) <= 1:
        return True
    first = rows.iloc[0]
    first_raw = raw_index.get((first["source_file"], int(first["source_row"])), {})
    for _, row in rows.iloc[1:].iterrows():
        row_raw = raw_index.get((row["source_file"], int(row["source_row"])), {})
        for field in fields:
            a, b = first[field], row[field]
            if field in MONEY_FIELDS:
                if pd.notna(a) and pd.notna(b):
                    if abs(float(a) - float(b)) > 1e-8:
                        return False
                elif pd.isna(a) and pd.isna(b):
                    ra, rb = _raw_text(first_raw.get(field)), _raw_text(row_raw.get(field))
                    if ra != rb:
                        return False
                else:
                    return False
            elif _same_value(a, b):
                continue
            elif pd.isna(a) and pd.isna(b):
                if _raw_text(first_raw.get(field)) != _raw_text(row_raw.get(field)):
                    return False
            else:
                return False
    return True


def _dedupe_financials(financial, raw_index):
    no_id = financial["report_id"].isna()
    missing_id_rows = financial.loc[no_id].copy()
    with_id = financial.loc[~no_id].copy()
    kept, conflicts, duplicate_rows = [], [], []
    for report_id, group in with_id.groupby("report_id", sort=False, dropna=False):
        if len(group) == 1:
            kept.append(group.iloc[0])
        elif _copy_equivalent(group, raw_index, REPORT_COMPARE):
            kept.append(group.iloc[0])
            duplicate_rows.extend(group.iloc[1:].to_dict("records"))
        else:
            conflicts.append(group.copy())
    clean = pd.DataFrame(kept).reset_index(drop=True) if kept else with_id.iloc[0:0].copy()
    conflict_frame = pd.concat(conflicts, ignore_index=True) if conflicts else with_id.iloc[0:0].copy()
    duplicate_frame = pd.DataFrame(duplicate_rows) if duplicate_rows else with_id.iloc[0:0].copy()
    return clean, missing_id_rows, conflict_frame, duplicate_frame


def _select_report_versions(reports, conflict_rows, missing_id_rows, all_visible_reports):
    paused = []
    selected = []
    version_reason = {"唯一候选": 0, "唯一终版链": 0, "并列/断链": 0, "自引用": 0, "循环引用": 0, "跨企业/年度引用": 0, "冲突前档": 0, "报告编号缺失": 0, "前档不可见但单候选保留": 0}
    blocked_pairs = set()

    for _, row in conflict_rows.iterrows():
        if pd.notna(row.get("firm_id")) and pd.notna(row.get("report_year")):
            blocked_pairs.add((str(row["firm_id"]), int(row["report_year"])))
    for pair in blocked_pairs:
        paused.append({"firm_id": pair[0], "report_year": pair[1], "reason": "同号冲突"})
    version_reason["同号冲突暂缓企业年度"] = len(blocked_pairs)
    for _, row in missing_id_rows.iterrows():
        if row.get("firm_match_status") == "unique_match" and pd.notna(row.get("report_year")):
            pair = (str(row["firm_id"]), int(row["report_year"]))
            if pair not in blocked_pairs:
                paused.append({"firm_id": pair[0], "report_year": pair[1], "reason": "报告编号缺失"})
                blocked_pairs.add(pair)
                version_reason["报告编号缺失"] += 1

    known_by_id = {str(r["report_id"]): r for _, r in all_visible_reports.loc[all_visible_reports["report_id"].notna()].iterrows()}
    conflict_ids = set(conflict_rows["report_id"].dropna().astype(str)) if not conflict_rows.empty else set()
    candidates = reports.loc[
        reports["firm_match_status"].eq("unique_match") & reports["report_year"].notna()
    ].copy()

    for (firm_id, year), group in candidates.groupby(["firm_id", "report_year"], sort=False):
        pair = (str(firm_id), int(year))
        if pair in blocked_pairs:
            continue
        ids = [str(x) for x in group["report_id"]]
        id_set = set(ids)
        parent = {}
        issue = None
        for _, row in group.iterrows():
            rid = str(row["report_id"])
            prior = row.get("supersedes_report_id")
            if pd.isna(prior):
                parent[rid] = None
                continue
            prior = str(prior)
            if prior == rid:
                issue = "自引用"
                break
            if prior in conflict_ids:
                issue = "冲突前档"
                break
            if prior in id_set:
                parent[rid] = prior
                continue
            known = known_by_id.get(prior)
            if known is not None and pd.notna(known.get("firm_id")) and (
                str(known["firm_id"]) != pair[0] or int(known["report_year"]) != pair[1]
            ):
                issue = "跨企业/年度引用"
                break
            parent[rid] = None
            if len(group) == 1:
                version_reason["前档不可见但单候选保留"] += 1
            else:
                issue = "并列/断链"
                break
        if issue:
            version_reason[issue] = version_reason.get(issue, 0) + 1
            paused.append({"firm_id": pair[0], "report_year": pair[1], "reason": issue, "report_ids": ",".join(ids)})
            continue
        if len(group) == 1:
            version_reason["唯一候选"] += 1
            selected.append(group.iloc[0])
            continue

        children = {}
        for child, prior in parent.items():
            if prior is not None:
                children.setdefault(prior, []).append(child)
        if any(len(ch) > 1 for ch in children.values()):
            version_reason["并列/断链"] += 1
            paused.append({"firm_id": pair[0], "report_year": pair[1], "reason": "并列/分支替代链", "report_ids": ",".join(ids)})
            continue
        heads = [rid for rid in ids if rid not in parent.values()]
        if len(heads) != 1:
            version_reason["并列/断链"] += 1
            paused.append({"firm_id": pair[0], "report_year": pair[1], "reason": "并列/断链", "report_ids": ",".join(ids)})
            continue
        walk, seen = [], set()
        current = heads[0]
        while current is not None and current not in seen:
            seen.add(current); walk.append(current); current = parent[current]
        if current is not None:
            version_reason["循环引用"] += 1
            paused.append({"firm_id": pair[0], "report_year": pair[1], "reason": "循环引用", "report_ids": ",".join(ids)})
            continue
        if len(walk) != len(group):
            version_reason["并列/断链"] += 1
            paused.append({"firm_id": pair[0], "report_year": pair[1], "reason": "并列/断链", "report_ids": ",".join(ids)})
            continue
        version_reason["唯一终版链"] += 1
        selected.append(group.loc[group["report_id"].astype(str).eq(heads[0])].iloc[0])

    selected_df = pd.DataFrame(selected).reset_index(drop=True) if selected else candidates.iloc[0:0].copy()
    paused_df = pd.DataFrame(paused)
    return candidates, selected_df, paused_df, version_reason


def _dedupe_record_ids(df, id_col, compare_cols):
    if df.empty:
        return df.copy(), set(), set(), {"duplicate_removed": 0, "conflict_ids": set()}
    valid = df.loc[df[id_col].notna()].copy()
    missing = df.loc[df[id_col].isna()].copy()
    kept, conflict_ids, removed = [], set(), 0
    for record_id, group in valid.groupby(id_col, sort=False):
        if len(group) == 1:
            kept.append(group.iloc[0])
        elif all(all(_same_value(group.iloc[0][c], row[c]) for c in compare_cols) for _, row in group.iloc[1:].iterrows()):
            kept.append(group.iloc[0]); removed += len(group) - 1
        else:
            conflict_ids.add(str(record_id))
    result = pd.DataFrame(kept).reset_index(drop=True) if kept else valid.iloc[0:0].copy()
    return result, conflict_ids, set(missing.index), {"duplicate_removed": removed, "conflict_ids": conflict_ids}


def _remove_superseded_and_bad(df, id_col, supersedes_col, compare_cols):
    dedup, conflict_ids, _, stats = _dedupe_record_ids(df, id_col, compare_cols)
    missing_id_rows = int(df[id_col].isna().sum())
    id_rows = {str(r[id_col]): r for _, r in dedup.loc[dedup[id_col].notna()].iterrows()}
    invalid_ids = set(conflict_ids)
    referenced = set()
    self_refs = set()
    cross_firm_refs = set()
    cycle_ids = set()
    for _, row in dedup.iterrows():
        rid = str(row[id_col]) if pd.notna(row[id_col]) else None
        prior = row.get(supersedes_col)
        if rid is None or pd.isna(prior):
            continue
        prior = str(prior)
        if rid == prior:
            self_refs.add(rid); invalid_ids.add(rid); continue
        target = id_rows.get(prior)
        if target is not None:
            if str(target.get("firm_id")) != str(row.get("firm_id")):
                cross_firm_refs.add(rid); invalid_ids.add(rid)
            else:
                referenced.add(prior)
    # Mark cycles in the visible supersession graph.
    edges = {}
    for _, row in dedup.iterrows():
        rid = str(row[id_col]) if pd.notna(row[id_col]) else None
        prior = row.get(supersedes_col)
        if rid and pd.notna(prior) and str(prior) in id_rows and str(id_rows[str(prior)].get("firm_id")) == str(row.get("firm_id")):
            edges[rid] = str(prior)
    for start in list(edges):
        seen, current = [], start
        while current in edges and current not in seen:
            seen.append(current); current = edges[current]
        if current in seen:
            cycle = seen[seen.index(current):]
            invalid_ids.update(cycle)
            cycle_ids.update(cycle)
    good = dedup.loc[~dedup[id_col].astype("string").isin(invalid_ids)].copy()
    good = good.loc[~good[id_col].astype("string").isin(referenced)].copy()
    stats.update({"missing_id_rows": missing_id_rows, "conflict_id_count": len(conflict_ids),
                  "self_refs": len(self_refs), "cross_firm_refs": len(cross_firm_refs),
                  "cycle_ids": len(cycle_ids), "superseded_ids": len(referenced),
                  "invalid_ids": invalid_ids})
    return good, stats


class PanelBuildSession:
    def __init__(self, cutoff):
        self.cutoff = pd.Timestamp(cutoff)
        self.tables = _load_clean_tables()
        self.raw_index = _raw_finance_index()
        self.visible = None
        self.matched = {}
        self.version_history = None
        self.selected_reports = None
        self.panel = None
        self.version_issues = None
        self.stage_counts = {}

    def step_visibility_and_append(self):
        self.visible, self.visibility_counts = _visible_tables(self.tables, self.cutoff)
        print("[2.1] 可见性与排除计数（published_date < cutoff）")
        print(pd.DataFrame(self.visibility_counts).T.to_string())

        finance = pd.concat([self.visible["financial_1"], self.visible["financial_2"]], ignore_index=True)
        bad_keys = set()
        bad_before = 0
        for entry in cleaning.CLEAN_EXCLUSIONS:
            for _, row in entry["rows"].iterrows():
                if pd.notna(row["published_date"]) and row["published_date"] < self.cutoff:
                    bad_keys.add((str(row["report_id"]), pd.Timestamp(row["published_date"])))
        if bad_keys:
            mask = finance.apply(lambda r: (str(r["report_id"]), r["published_date"]) in bad_keys, axis=1)
            bad_before = int(mask.sum())
            finance = finance.loc[~mask].copy()
        self.visible_financial_all = pd.concat([self.visible["financial_1"], self.visible["financial_2"]], ignore_index=True)
        self.financial_after_crossbatch = finance.reset_index(drop=True)
        self.crossbatch_excluded = bad_before
        print("[2.2] 两批可见财报拼接行数", len(self.visible_financial_all), "；按第2题超限清单拦截跨批同号行", bad_before)
        print(self.financial_after_crossbatch.head(10).to_string(index=False))

    def step_match_firms(self):
        if self.visible is None:
            self.step_visibility_and_append()
        for key in ["financial", "registry", "profile", "key_history"]:
            source = self.financial_after_crossbatch if key == "financial" else self.visible[key]
            matched, stat = _match_firms(source, self.visible["crosswalk"])
            self.matched[key] = matched
            self.stage_counts[f"match_{key}"] = stat
            print(f"\n[2.3] {key} firm_id 匹配", stat)
            if stat["零匹配"] or stat["多匹配"]:
                print("未唯一匹配代表记录（最多10行）\n", matched.loc[~matched["firm_match_status"].eq("unique_match"), ["source_file", "source_row", "source_code", "code_reference_date", "firm_match_status"]].head(10).to_string(index=False))
        print("唯一匹配财报前10行\n", self.matched["financial"].loc[self.matched["financial"]["firm_match_status"].eq("unique_match")].head(10).to_string(index=False))

    def step_resolve_reports(self):
        if not self.matched:
            self.step_match_firms()
        clean, missing, conflicts, duplicates = _dedupe_financials(self.matched["financial"], self.raw_index)
        # Carry report identity from all original copies into conflict diagnostics for affected-year suspension.
        for target in [conflicts, missing]:
            if not target.empty:
                extra, _ = _match_firms(target, self.visible["crosswalk"])
                target.loc[:, "firm_id"] = extra["firm_id"].to_numpy()
                target.loc[:, "firm_match_status"] = extra["firm_match_status"].to_numpy()
        candidates, selected, paused, reasons = _select_report_versions(clean, conflicts, missing, self.matched["financial"])
        self.version_history = candidates
        self.selected_reports = selected
        self.version_issues = paused
        self.stage_counts["report_versions"] = reasons
        self.stage_counts["report_duplicates_removed"] = len(duplicates)
        self.stage_counts["report_missing_id_rows"] = len(missing)
        self.stage_counts["report_conflict_source_rows"] = len(conflicts)
        print("\n[2.4] 副本与版本诊断（按原因注明口径）")
        print({"缺少report_id（来源行）": len(missing), "同号等价副本去重（来源行）": len(duplicates), "同号冲突（来源行）": len(conflicts), "版本诊断（企业年度）": reasons, "暂缓企业年度": len(paused), "入选报告": len(selected)})
        if len(conflicts): print("同号冲突代表记录\n", conflicts[["source_file", "source_row", "report_id", "firm_id", "report_year"]].head(10).to_string(index=False))
        if len(paused): print("暂缓代表记录\n", paused.head(10).to_string(index=False))
        print("入选报告前10行\n", selected.head(10).to_string(index=False))

    def step_join_registry(self):
        if self.selected_reports is None:
            self.step_resolve_reports()
        registry = self.matched["registry"].loc[self.matched["registry"]["firm_match_status"].eq("unique_match")].copy()
        fields = [c for c in registry.columns if c not in SOURCE_META | {"firm_match_status"}]
        registry_active, stats = _remove_superseded_and_bad(registry, "registry_record_id", "supersedes_record_id", fields)
        self.registry_active = registry_active
        self.registry_version_stats = stats
        print("\n[2.5] 登记记录版本诊断", {k: v for k, v in stats.items() if not isinstance(v, set)})
        self._append_registry()

    def _append_registry(self):
        rows = []
        index = {str(fid): group for fid, group in self.registry_active.groupby("firm_id", dropna=True)}
        for _, report in self.selected_reports.iterrows():
            group = index.get(str(report["firm_id"]))
            if group is None or group.empty:
                record, status = None, "no_valid_record"
            elif len(group) > 1:
                record, status = None, "multiple_valid_records"
            else:
                record, status = group.iloc[0], "matched"
            rows.append({"registry_record_id": pd.NA if record is None else record["registry_record_id"],
                         "firm_name": pd.NA if record is None else record["firm_name"],
                         "established_date": pd.NaT if record is None else record["established_date"],
                         "exit_date": pd.NaT if record is None else record["exit_date"],
                         "registry_match_status": status})
        add = pd.DataFrame(rows)
        self.with_registry = pd.concat([self.selected_reports.reset_index(drop=True), add], axis=1)
        print("登记连接状态", self.with_registry["registry_match_status"].value_counts(dropna=False).to_dict())
        print(self.with_registry[["firm_id", "report_year", "report_id", "firm_name", "established_date", "exit_date", "registry_match_status"]].head(10).to_string(index=False))

    def step_join_profile(self):
        if not hasattr(self, "with_registry"):
            self.step_join_registry()
        profile = self.matched["profile"].loc[self.matched["profile"]["firm_match_status"].eq("unique_match")].copy()
        fields = [c for c in profile.columns if c not in SOURCE_META | {"firm_match_status"}]
        active, stats = _remove_superseded_and_bad(profile, "profile_record_id", "supersedes_record_id", fields)
        self.profile_active = active
        self.profile_version_stats = stats
        report_end = pd.to_datetime(self.with_registry["report_year"].astype("Int64").astype("string") + "-12-31", errors="coerce")
        matched_rows = []
        for i, report in self.with_registry.iterrows():
            end_date = report_end.iloc[i]
            candidates = active.loc[(active["firm_id"].astype("string") == str(report["firm_id"])) & active["valid_from"].notna() & (active["valid_from"] <= end_date)]
            end_ok = candidates["valid_to_was_blank"].fillna(False) | (candidates["valid_to"].notna() & (end_date < candidates["valid_to"]))
            if "valid_to_parse_failed" in candidates:
                end_ok &= ~candidates["valid_to_parse_failed"].fillna(False)
            candidates = candidates.loc[end_ok]
            record = candidates.iloc[0] if len(candidates) == 1 else None
            status = "matched" if len(candidates) == 1 else ("no_valid_record" if len(candidates) == 0 else "multiple_valid_records")
            matched_rows.append({"profile_record_id": pd.NA if record is None else record["profile_record_id"],
                                 "industry": pd.NA if record is None else record["industry"],
                                 "district": pd.NA if record is None else record["district"],
                                 "enterprise_type": pd.NA if record is None else record["enterprise_type"],
                                 "profile_match_status": status})
        self.with_profile = pd.concat([self.with_registry.reset_index(drop=True), pd.DataFrame(matched_rows)], axis=1)
        print("\n[2.6] 属性记录版本诊断", {k: v for k, v in stats.items() if not isinstance(v, set)})
        print("属性连接状态", self.with_profile["profile_match_status"].value_counts(dropna=False).to_dict())
        print(self.with_profile[["firm_id", "report_year", "report_id", "industry", "district", "enterprise_type", "profile_match_status"]].head(10).to_string(index=False))

    def step_join_key_history(self):
        if not hasattr(self, "with_profile"):
            self.step_join_profile()
        kh = self.matched["key_history"].loc[self.matched["key_history"]["firm_match_status"].eq("unique_match")].copy()
        fields = [c for c in kh.columns if c not in SOURCE_META | {"firm_match_status"}]
        active, stats = _remove_superseded_and_bad(kh, "list_record_id", "supersedes_record_id", fields)
        self.key_active = active
        self.key_version_stats = stats
        rows = []
        for _, report in self.with_profile.iterrows():
            group = active.loc[(active["firm_id"].astype("string") == str(report["firm_id"])) & (active["list_year"] == report["report_year"])]
            record = group.iloc[0] if len(group) == 1 else None
            status = "matched" if len(group) == 1 else ("no_valid_record" if len(group) == 0 else "multiple_valid_records")
            flag = record["is_key"] if record is not None and record["is_key"] in {"是", "否"} else "未知"
            rows.append({"list_record_id": pd.NA if record is None else record["list_record_id"], "is_key": flag, "rating": pd.NA if record is None else record["rating"], "key_match_status": status})
        self.with_key = pd.concat([self.with_profile.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
        print("\n[2.7] 重点名录记录版本诊断", {k: v for k, v in stats.items() if not isinstance(v, set)})
        print("名录连接状态", self.with_key["key_match_status"].value_counts(dropna=False).to_dict())
        print("重点身份", self.with_key["is_key"].value_counts(dropna=False).to_dict())
        print(self.with_key[["firm_id", "report_year", "report_id", "is_key", "rating", "key_match_status"]].head(10).to_string(index=False))

    def step_join_indicators_and_validate(self):
        if not hasattr(self, "with_key"):
            self.step_join_key_history()
        ind = self.visible["indicators"].copy()
        compare_cols = [c for c in ind.columns if c not in SOURCE_META | {"report_id"}]
        ind, ind_conflicts, _, ind_stats = _dedupe_record_ids(ind.rename(columns={"report_id": "_ind_id"}), "_ind_id", compare_cols)
        ind = ind.rename(columns={"_ind_id": "report_id"})
        conflict_ids = ind_conflicts
        groups = {str(r["report_id"]): r for _, r in ind.iterrows()}
        report_ids_conflict = set()
        # _dedupe_record_ids returns conflict ids; preserve them so joins never multiply the report rows.
        report_ids_conflict.update(str(x) for x in conflict_ids)
        added = []
        metric_fields = ["quick_ratio", "current_ratio", "roe", "asset_liability_ratio", "roe_prior_report_id"]
        for _, report in self.with_key.iterrows():
            rid = str(report["report_id"])
            record = groups.get(rid) if rid not in report_ids_conflict else None
            status = "matched" if record is not None else ("conflicting_records" if rid in report_ids_conflict else "no_match")
            added.append({**{c: pd.NA if record is None else record[c] for c in metric_fields}, "indicator_match_status": status})
        before = self.with_key.copy()
        self.panel = pd.concat([before.reset_index(drop=True), pd.DataFrame(added)], axis=1)
        base_cols = ["firm_id", "report_year", "report_id", *MONEY_FIELDS, "employees"]
        changed_fields = []
        for field in base_cols:
            left = before[field].reset_index(drop=True)
            right = self.panel[field].reset_index(drop=True)
            equal = (left.fillna("__NA__").astype(str) == right.fillna("__NA__").astype(str)).all()
            if not equal: changed_fields.append(field)
        unique_key = not self.panel.duplicated(["firm_id", "report_year"]).any()
        same_rows = len(self.panel) == len(self.selected_reports)
        counts = {
            "入选报告数": len(self.selected_reports),
            "连接后企业年度行数": len(self.panel),
            "企业数": self.panel["firm_id"].nunique(),
            "企业年度唯一": unique_key,
            "连接前后行数相同": same_rows,
            "连接前后基础字段变化": changed_fields,
            "登记未匹配": int((self.panel["registry_match_status"] != "matched").sum()),
            "属性未匹配": int((self.panel["profile_match_status"] != "matched").sum()),
            "名录未匹配": int((self.panel["key_match_status"] != "matched").sum()),
            "指标未匹配": int((self.panel["indicator_match_status"] != "matched").sum()),
        }
        self.stage_counts["join_check"] = counts
        print("\n[2.8] 指标记录核查", {"同号重复删除": ind_stats["duplicate_removed"], "同号冲突编号": len(conflict_ids)})
        print("\n[2.9] 企业年度连接检查", counts)
        print("\n最终企业年度表前10行（本阶段仅留内存）\n", self.panel.head(10).to_string(index=False))
        if not unique_key or not same_rows or changed_fields:
            raise AssertionError(f"企业年度连接检查失败: {counts}")
        return self.panel

    def run_all(self, verbose=False):
        # Used by later cutoff comparisons; keep output quiet unless explicitly requested.
        self.step_visibility_and_append()
        self.step_match_firms()
        self.step_resolve_reports()
        self.step_join_registry()
        self.step_join_profile()
        self.step_join_key_history()
        return self.step_join_indicators_and_validate()


def build_panel(cutoff, session=None, verbose=False):
    """Build the full cutoff-aware panel. Data stays in memory; no files are written."""
    if session is None:
        session = PanelBuildSession(cutoff)
        if verbose:
            return session.run_all(verbose=True)
        with redirect_stdout(StringIO()):
            return session.run_all(verbose=False)
    if pd.Timestamp(cutoff) != session.cutoff:
        raise ValueError("session cutoff does not match requested cutoff")
    return session.step_join_indicators_and_validate()
