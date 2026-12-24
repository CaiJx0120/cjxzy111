from pathlib import Path
import re
import unicodedata
import pandas as pd

DATA_DIR = Path("data")
SPECS = {
    "registry": ("enterprise_registry.csv", "csv", "registry_record_id", ["published_date", "exit_date", "established_date", "code_reference_date"]),
    "profile": ("enterprise_profile_history.xlsx", "excel", "profile_record_id", ["published_date", "valid_to", "valid_from", "code_reference_date"]),
    "financial_1": ("financial_batch_1.csv", "csv", "report_id", ["published_date", "code_reference_date"]),
    "financial_2": ("financial_batch_2.xlsx", "excel", "report_id", ["published_date", "code_reference_date"]),
    "crosswalk": ("entity_crosswalk.csv", "crosswalk", None, ["valid_from", "valid_to", "published_date"]),
    "key_history": ("key_enterprise_history.xlsx", "excel", "list_record_id", ["published_date", "code_reference_date"]),
    "indicators": ("financial_indicators.csv", "csv", "report_id", ["published_date"]),
}
ID_COLS = {"report_id", "roe_prior_report_id", "registry_record_id", "profile_record_id", "list_record_id",
           "supersedes_record_id", "supersedes_report_id", "source_id", "source_code", "firm_id"}
MISSING = {"", "na", "n/a", "null", "--"}
CLEAN_EXCLUSIONS = []

def norm_text(x):
    if pd.isna(x): return pd.NA
    s = unicodedata.normalize("NFKC", str(x)).replace("\ufeff", "").replace("\u200b", "").strip()
    if s.casefold() in MISSING: return pd.NA
    return s if s else pd.NA

def parse_date(x):
    if pd.isna(x): return pd.NaT
    s = str(x).strip()
    if re.fullmatch(r"\d+(?:\.0)?", s):
        try: return pd.Timestamp("1899-12-30") + pd.to_timedelta(float(s), unit="D")
        except Exception: return pd.NaT
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", s): return pd.NaT
    if not re.fullmatch(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}", s): return pd.NaT
    return pd.to_datetime(s.replace("/", "-"), format="%Y-%m-%d", errors="coerce")

def parse_num(x):
    if pd.isna(x): return float("nan")
    s = str(x).strip().replace("\u2212", "-").replace("￥", "").replace("¥", "").replace("元", "").replace("万元", "").replace(" ", "")
    neg = s.startswith("(") and s.endswith(")")
    if neg: s = s[1:-1].strip()
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s: s = s.replace(",", ".")
    s = s.replace("%", "")
    try:
        v = float(s)
        return -abs(v) if neg else v
    except Exception: return float("nan")

def raw_read(key):
    filename, kind, _, _ = SPECS[key]
    path = DATA_DIR / filename
    if kind == "crosswalk":
        df = pd.read_csv(path, encoding="utf-8", sep=",", dtype=str, keep_default_na=False)
        first_row = 2
    elif kind == "csv":
        df = pd.read_csv(path, encoding="gb18030", sep=";", dtype=str, keep_default_na=False)
        first_row = 2
    else:
        df = pd.read_excel(path, sheet_name="data", header=2, dtype=str, keep_default_na=False)
        first_row = 4
    df.columns = [unicodedata.normalize("NFKC", str(c)).replace("\ufeff", "").replace("\u200b", "").strip().removeprefix("来源_") for c in df.columns]
    df["source_file"] = filename
    df["source_row"] = range(first_row, first_row + len(df))
    return df

def clean_one(key):
    filename, _, key_col, date_cols = SPECS[key]
    raw = raw_read(key)
    print(f"\n{'='*88}\n{key}: {filename}\n[1/5] 原始前10行与行列/类型/空值")
    raw_missing = raw.apply(lambda col: col.map(lambda x: pd.isna(x) or str(x).strip().casefold() in MISSING)).sum()
    print("shape", raw.shape, "\nraw dtypes", raw.dtypes.astype(str).to_dict(), "\nraw missing (blank/NA tokens)", raw_missing.to_dict())
    print(raw.head(10).to_string(index=False))
    before_types = raw.dtypes.astype(str).to_dict(); before_nulls = raw_missing.to_dict()

    df = raw.copy()
    # Normalize column names and values; reject invalid duplicate headers after normalization.
    if df.columns.duplicated().any(): raise ValueError(f"normalized duplicate headers: {df.columns[df.columns.duplicated()].tolist()}")
    for c in df.columns:
        if c not in {"source_file", "source_row"}: df[c] = df[c].map(norm_text)
    # Explicitly remove export metadata and unnamed spreadsheet index columns.
    drop_cols = [c for c in df.columns if c == "export_batch_note" or c.casefold().startswith("unnamed:")]
    df = df.drop(columns=drop_cols, errors="ignore")
    row_text = df.drop(columns=["source_file", "source_row"], errors="ignore").astype("string").fillna("")
    blank = row_text.eq("").all(axis=1)
    repeated_header = pd.Series(False, index=df.index)
    for c in row_text.columns:
        repeated_header |= row_text[c].str.casefold().eq(str(c).casefold())
    summary = row_text.apply(lambda col: col.str.contains(r"^(?:合计|总计|汇总)$", regex=True, na=False)).any(axis=1)
    business_bad = blank | repeated_header | summary
    row_reasons = {"全空行": int(blank.sum()), "重复表头": int(repeated_header.sum()), "汇总行": int(summary.sum())}
    # Apply exclusions without counting overlapping rows twice.
    excluded = blank | repeated_header | summary
    df = df.loc[~excluded].copy()
    comparison_cols = [c for c in df.columns if c not in {"source_file", "source_row"}]
    normalized_duplicate_count = int(df.duplicated(subset=comparison_cols).sum())
    df = df.drop_duplicates(subset=comparison_cols, keep="first")
    duplicate_removed = normalized_duplicate_count

    errs = {}
    examples = {}
    # Dates: distinguish a truly blank valid_to from a nonblank unparsable value.
    valid_to_blank = int(df["valid_to"].isna().sum()) if "valid_to" in df else 0
    valid_to_bad = 0
    if "valid_to" in df:
        df["valid_to_was_blank"] = df["valid_to"].isna()
    for c in date_cols:
        if c in df:
            original = df[c].copy()
            parsed = original.map(parse_date)
            if c == "valid_to":
                valid_to_bad = int((original.notna() & parsed.isna()).sum())
                df["valid_to_parse_failed"] = original.notna() & parsed.isna()
                if valid_to_bad: examples[f"日期无法解析:{c}"] = df.loc[original.notna() & parsed.isna(), ["source_row", c]].head(10)
            errs[f"日期无法解析:{c}"] = int((original.notna() & parsed.isna()).sum())
            if errs[f"日期无法解析:{c}"] and c != "valid_to": examples[f"日期无法解析:{c}"] = df.loc[original.notna() & parsed.isna(), ["source_row", c]].head(10)
            df[c] = pd.to_datetime(parsed)

    # Numeric conversions and unit normalization.
    amount_cols = [c for c in ["revenue", "assets", "liabilities", "equity", "net_profit"] if c in df]
    for c in amount_cols + (["employees"] if "employees" in df else []):
        original = df[c].copy(); vals = original.map(parse_num)
        errs[f"数值无法解析:{c}"] = int((original.notna() & vals.isna()).sum())
        if errs[f"数值无法解析:{c}"]: examples[f"数值无法解析:{c}"] = df.loc[original.notna() & vals.isna(), ["source_row", c]].head(10)
        df[c] = vals
    if "amount_unit" in df and amount_cols:
        factors = {"元": 0.0001, "万元": 1.0, "百万元": 100.0, "百万": 100.0}
        unit = df["amount_unit"].astype("string").str.strip()
        unknown = unit.notna() & ~unit.isin(factors)
        errs["金额单位缺失"] = int(unit.isna().sum())
        errs["金额单位未知"] = int(unknown.sum())
        if unknown.any(): examples["金额单位未知"] = df.loc[unknown, ["source_row", "amount_unit"]].head(10)
        for c in amount_cols: df[c] = df[c] * unit.map(factors).astype("float64")
        df["amount_unit"] = "万元"
    for c in ["list_year", "report_year", "version"]:
        if c in df:
            original = df[c].copy(); nums = original.map(parse_num)
            errs[f"整数无法解析:{c}"] = int((original.notna() & nums.isna()).sum())
            if c != "version" or nums.notna().all():
                df[c] = pd.array(nums, dtype="Int64")
    if "employees" in df:
        bad_emp = df["employees"].notna() & ((df["employees"] < 0) | (df["employees"] % 1 != 0))
        errs["员工数负数或非整数"] = int(bad_emp.sum())
        if bad_emp.any(): examples["员工数负数或非整数"] = df.loc[bad_emp, ["source_row", "employees"]].head(10)
        df.loc[bad_emp, "employees"] = float("nan")
    for c in ["revenue", "assets", "liabilities"]:
        if c in df:
            bad_negative = df[c] < 0
            errs[f"负值:{c}"] = int(bad_negative.sum())
            if bad_negative.any(): examples[f"负值:{c}"] = df.loc[bad_negative, ["source_row", c]].head(10)
            df.loc[bad_negative, c] = float("nan")
    if "ratio_unit" in df:
        factor = df["ratio_unit"].map({"%": 0.01, "百分比": 0.01, "小数": 1.0, "decimal": 1.0, "ratio": 1.0})
        errs["指标单位未知"] = int((df["ratio_unit"].notna() & factor.isna()).sum())
        if errs["指标单位未知"]: examples["指标单位未知"] = df.loc[df["ratio_unit"].notna() & factor.isna(), ["source_row", "ratio_unit"]].head(10)
        indcols = [c for c in ["quick_ratio", "current_ratio", "roe", "asset_liability_ratio"] if c in df]
        for c in indcols:
            vals = df[c].map(parse_num); errs[f"数值无法解析:{c}"] = int((df[c].notna() & vals.isna()).sum())
            if errs[f"数值无法解析:{c}"]: examples[f"数值无法解析:{c}"] = df.loc[df[c].notna() & vals.isna(), ["source_row", c]].head(10)
            df[c] = vals * factor
        if "total_asset_turnover" in df:
            allblank = bool(df["total_asset_turnover"].isna().all())
            errs["total_asset_turnover全空核实"] = int(allblank)
            if allblank: df = df.drop(columns="total_asset_turnover")
    # IDs are explicitly kept as nullable strings, preserving leading zeros.
    for c in ID_COLS.intersection(df.columns): df[c] = df[c].astype("string")
    if "firm_id" in df: df["firm_id"] = df["firm_id"].astype("string")
    if "published_date" in df and "established_date" in df:
        invalid = df["published_date"].notna() & df["established_date"].notna() & (df["published_date"] < df["established_date"])
        errs["公布日早于成立日并置缺失"] = int(invalid.sum()); df.loc[invalid, "published_date"] = pd.NaT
    if key in {"financial_1", "financial_2"}:
        diff = df["assets"] - df["liabilities"] - df["equity"]
        over = diff.abs() > 0.03
        errs["会计恒等式超限剔除"] = int(over.sum())
        errs["亏损记录"] = int((df["net_profit"] < 0).sum())
        errs["负权益记录"] = int((df["equity"] < 0).sum())
        if over.any(): print("恒等式超限代表记录", df.loc[over, ["report_id", "published_date", "assets", "liabilities", "equity"]].head(10).to_string(index=False))
        if over.any(): examples["会计恒等式超限剔除"] = df.loc[over, ["source_row", "report_id", "published_date", "assets", "liabilities", "equity"]].head(10)
        if over.any(): CLEAN_EXCLUSIONS.append({"table": key, "rows": df.loc[over, ["source_file", "source_row", "report_id", "published_date"]].copy()})
        df = df.loc[~over].copy()
    # Five deliverables: type/null comparison, duplicate/key diagnostics, exceptions, clean preview/count.
    print("\n[2/5] 清洗前后逐列类型与空值数")
    aft_types = df.dtypes.astype(str).to_dict(); aft_nulls = df.isna().sum().to_dict()
    print(pd.DataFrame({"before_type": pd.Series(before_types), "after_type": pd.Series(aft_types), "before_null": pd.Series(before_nulls), "after_null": pd.Series(aft_nulls)}).to_string())
    ref_diag = {}
    for ref_col in ["supersedes_record_id", "supersedes_report_id"]:
        if ref_col in df:
            target_col = "registry_record_id" if key == "registry" else ("profile_record_id" if key == "profile" else ("list_record_id" if key == "key_history" else ("report_id" if "report_id" in df else key_col)))
            if target_col in df:
                targets = set(df[target_col].dropna().astype(str))
                refs = df[ref_col].dropna().astype(str)
                ref_diag[f"{ref_col}_缺失目标"] = int((~refs.isin(targets)).sum())
                ref_diag[f"{ref_col}_自引用"] = int((refs.values == df.loc[refs.index, target_col].astype(str).values).sum())
    if key == "indicators" and "financial_1_clean" in globals():
        targets = set(pd.concat([financial_1_clean["report_id"], financial_2_clean["report_id"]]).dropna().astype(str))
        refs = df["roe_prior_report_id"].dropna().astype(str)
        missing_target = ~refs.isin(targets)
        self_reference = refs.values == df.loc[refs.index, "report_id"].astype(str).values
        ref_diag["roe_prior_report_id_两批财报缺失目标"] = int(missing_target.sum())
        ref_diag["roe_prior_report_id_自引用"] = int(self_reference.sum())
        if missing_target.any(): examples["roe_prior_report_id缺少目标"] = df.loc[refs.index[missing_target], ["source_row", "report_id", "roe_prior_report_id"]].head(10)
        if self_reference.any(): examples["roe_prior_report_id自引用"] = df.loc[refs.index[self_reference], ["source_row", "report_id", "roe_prior_report_id"]].head(10)
    if key == "crosswalk":
        ref_diag["source_code缺失"] = int(df["source_code"].isna().sum())
        ref_diag["firm_id缺失"] = int(df["firm_id"].isna().sum())
        ref_diag["source_code+valid_from+valid_to重复"] = int(df.duplicated(subset=["source_code", "valid_from", "valid_to"], keep=False).sum())
    category_diag = {c: df[c].value_counts(dropna=False).to_dict() for c in ["is_key", "rating"] if c in df}
    raw_comparison_cols = [c for c in raw.columns if c not in {"source_file", "source_row"}]
    final_comparison_cols = [c for c in df.columns if c not in {"source_file", "source_row"}]
    print({"原始完全重复数": int(raw.duplicated(subset=raw_comparison_cols).sum()), "规范化后完全重复数": normalized_duplicate_count, "清洗后完全重复数": int(df.duplicated(subset=final_comparison_cols).sum()), "完全重复删除数": int(duplicate_removed), "业务键": key_col, "键缺失": int(df[key_col].isna().sum()) if key_col and key_col in df else "不适用", "键重复": int(df[key_col].duplicated(keep=False).sum()) if key_col and key_col in df else "不适用", "引用诊断": ref_diag, "类别诊断": category_diag})
    print("\n[4/5] 异常原因计数", {**row_reasons, **errs, "valid_to原始空值": valid_to_blank, "valid_to非空但无法解析": valid_to_bad})
    for reason, frame in examples.items(): print(f"代表记录 {reason}（最多10行）\n{frame.to_string(index=False)}")
    print("\n[5/5] 清洗后前10行与业务行数", len(df)); print(df.head(10).to_string(index=False))
    return df

def highest_revenue(df, label):
    i = df["revenue"].idxmax()
    row = df.loc[i]
    source = raw_read("financial_1" if label == "批1" else "financial_2")
    original = source.loc[source["source_row"].eq(row["source_row"])].iloc[0]
    print(f"\n{label} 营收最高案例：来源={row['source_file']} 原始行={row['source_row']} report_id={row['report_id']} 原营收={original['revenue']} 原单位={original['amount_unit']} 换算后={row['revenue']} 万元")

def run_stage1():
    global registry_clean, profile_clean, financial_1_clean, financial_2_clean, crosswalk_clean, key_history_clean, indicators_clean
    registry_clean = clean_one("registry")
    profile_clean = clean_one("profile")
    financial_1_clean = clean_one("financial_1"); highest_revenue(financial_1_clean, "批1")
    financial_2_clean = clean_one("financial_2"); highest_revenue(financial_2_clean, "批2")
    crosswalk_clean = clean_one("crosswalk")
    key_history_clean = clean_one("key_history")
    indicators_clean = clean_one("indicators")
