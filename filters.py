"""Data loading, cleaning and filtering.

Nothing here draws anything: app.py asks this file for data, charts.py plots it.
Cleaning is split in two:
  * general steps that work on any CSV
  * astronaut-specific fixes, which only run when their columns exist
so another dataset can be dropped into data/ without rewriting the app.
"""
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).parent / "data"

OCCUPATIONS = {
    "msp": "Mission specialist",
    "psp": "Payload specialist",
    "commander": "Commander",
    "pilot": "Pilot",
    "flight engineer": "Flight engineer",
    "space tourist": "Spaceflight participant",
    "other (space tourist)": "Spaceflight participant",
    "other (journalist)": "Spaceflight participant",
    "spaceflight participant": "Spaceflight participant",
}
COUNTRIES = {
    "U.S.": "USA",
    "U.S.S.R/Russia": "USSR/Russia",
    "U.S.S.R/Ukraine": "USSR/Ukraine",
    "U.K.": "UK",
    "U.K./U.S.": "UK/USA",
    "Hungry": "Hungary",
    "Malysia": "Malaysia",
    "Netherland": "Netherlands",
    "Korea": "South Korea",
    "Republic of South Africa": "South Africa",
}
# Mixed-up shuttle names. The year and flight hours match a different mission.
# (name, year in file) -> correct mission
MISSION_FIXES = {
    ("Nicollier, Claude", 1993): "STS-61",
    ("Ross, Jerry L.", 1985): "STS-61-B",
    ("Oswald, Stephen S.", 1993): "STS-56",
    ("Oswald, Stephen S.", 1995): "STS-67",
}
# Wrong flight years: (name, mission) -> real year
YEAR_FIXES = {
    ("Yang, Liwei", "Shenzhou 5"): 2003,
    ("Nie Haisheng", "Shenzhou 10"): 2013,
    ("Garan, Ronald J., Jr.", "27"): 2011,
}
# Wrong flight hours: (name, year) -> hours
HOURS_FIXES = {
    # Exactly 2.5 times too long: 10383.25 / 2.5 = 173 days, 6902.35 / 2.5 = 115 days
    ("Kimbrough, Robert S.", 2016): 4153.3,
    ("Borisenko, Andrei", 2016): 4153.3,
    ("Ryzhikov, Sergey", 2016): 4153.3,
    ("Onishi, Takuya", 2016): 2760.94,
    ("Rubins, Kathleen", 2016): 2760.94,
    # Copied from the crewmate who flew the same flight
    ("Rakesh Sharma", 1984): 189.0,
    ("Arnaldo Tamayo Mendez", 1980): 188.0,
    ("Kopra, Timothy L.", 2015): 4462.0,
    ("Malenchenko, Yuri", 2015): 4462.0,
    ("Korniyenko, Mikhail", 2015): 8163.0,
}
CRAFT_COLUMNS = ["mission_title", "ascend_shuttle", "in_orbit", "descend_shuttle"]


# ---------------------------------------------------------------- loading
def find_dataset():
    """Return the first CSV inside data/."""
    files = sorted(DATA_DIR.glob("*.csv"))
    if not files:
        raise FileNotFoundError("Put a .csv file inside the data/ folder.")
    return files[0]


def load_raw(path=None):
    return pd.read_csv(path or find_dataset())


# ---------------------------------------------------------------- cleaning
def text_columns(df):
    return [c for c in df.columns
            if pd.api.types.is_string_dtype(df[c]) or df[c].dtype == object]


def clean_general(df, log):
    """Steps that make sense for any table."""
    df = df.copy()

    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    log.append(("Exact duplicate rows removed", before - len(df)))

    changed = 0
    for col in text_columns(df):
        old = df[col].astype(object)
        # \xad is an invisible "soft hyphen" that hides inside some names
        new = old.where(old.isna(), old.astype(str)
                        .str.replace("\xad", "-", regex=False)
                        .str.replace(r"\s+", " ", regex=True)
                        .str.replace(r"-\s+(?=\d)", "-", regex=True)
                        .str.strip())
        changed += int((old.notna() & (old != new)).sum())
        df[col] = new
    log.append(("Text cells with hidden characters or extra spaces fixed", changed))

    # Turn columns called "date"/"time" into real dates when most values parse
    for col in text_columns(df):
        if any(word in col.lower() for word in ("date", "time")):
            parsed = pd.to_datetime(df[col], errors="coerce")
            if parsed.notna().mean() > 0.8:
                df[col] = parsed

    missing = 0
    for col in text_columns(df):
        missing += int(df[col].isna().sum())
        df[col] = df[col].fillna("Unknown").astype(str)
    log.append(("Missing text values filled with 'Unknown'", missing))
    return df


def tidy_craft(series):
    """One spelling per spacecraft: 'STS 51C', 'sts-51-C' -> 'STS-51-C'."""
    s = series.astype(str)
    s = s.str.replace("Saluyt", "Salyut", regex=False)
    s = s.str.replace(r"^(soyuz|apollo|gemini)", lambda m: m.group(1).title(), regex=True)
    s = s.str.replace(r"(?i)^STS[\s-]*(\d+)[\s-]*([A-Z])\b.*$", r"STS-\1-\2", regex=True)
    s = s.str.replace(r"(?i)^STS[\s-]*(\d+)\b(?!-[A-Z]$).*$", r"STS-\1", regex=True)
    s = s.str.replace(r"^Soyuz[\s-](TMA|TM|T)-?(\d)", r"Soyuz \1-\2", regex=True)
    s = s.str.replace("STS-151-C", "STS-51-C", regex=False)
    return s


def clean_astronauts(df, log):
    """Fixes for problems found in astronauts.csv (see notebooks/analysis.ipynb)."""
    fixed = 0
    for col in CRAFT_COLUMNS:
        new = tidy_craft(df[col])
        fixed += int((new != df[col]).sum())
        df[col] = new
    log.append(("Spacecraft and mission names given one spelling", fixed))

    key = df["occupation"].str.lower()
    df["occupation"] = key.map(OCCUPATIONS).fillna(df["occupation"])
    log.append(("Occupation labels rewritten as 6 clear roles", len(df)))

    new = df["nationality"].replace(COUNTRIES)
    typos = df["nationality"].isin(["Hungry", "Malysia", "Netherland"]).sum()
    df["nationality"] = new
    log.append(("Country spelling mistakes corrected", int(typos)))

    for (name, year), mission in MISSION_FIXES.items():
        row = (df["name"] == name) & (df["year_of_mission"] == year)
        df.loc[row, CRAFT_COLUMNS] = mission
    log.append(("Shuttle missions with the wrong name corrected", len(MISSION_FIXES)))

    # A shuttle crew flies together, so one member with another year is a typo.
    shuttle = df["mission_title"].str.startswith("STS-")
    crew_year = (df[shuttle].groupby("mission_title")["year_of_mission"]
                 .transform(lambda y: y.mode().iloc[0]))
    wrong = crew_year.index[df.loc[crew_year.index, "year_of_mission"] != crew_year]
    df.loc[wrong, "year_of_mission"] = crew_year[wrong].astype(int)
    for (name, mission), year in YEAR_FIXES.items():
        df.loc[(df["name"] == name) & (df["mission_title"] == mission), "year_of_mission"] = year
    log.append(("Mission years corrected (shuttle crews compared, plus 3 known errors)",
                len(wrong) + len(YEAR_FIXES)))

    bad = df["year_of_selection"] > df["year_of_mission"]
    df["year_of_selection"] = df["year_of_selection"].astype(float).mask(bad)
    log.append(("Selection years after the flight itself, set to missing", int(bad.sum())))

    fixed = 0
    for (name, year), hours in HOURS_FIXES.items():
        row = (df["name"] == name) & (df["year_of_mission"] == year)
        df.loc[row, "hours_mission"] = hours
        fixed += int(row.sum())
    log.append(("Impossible mission hours corrected from crewmates or known flight time", fixed))

    # People who went up and came down on the same shuttle spent the same time in space
    same = df["mission_title"].str.startswith("STS-") & (df["hours_mission"] >= 1) & (
        df["ascend_shuttle"] == df["descend_shuttle"])
    crew = df[same].groupby("ascend_shuttle")["hours_mission"].transform("median")
    off = crew.index[(df.loc[crew.index, "hours_mission"] / crew - 1).abs() > 0.1]
    df.loc[off, "hours_mission"] = crew[off]
    log.append(("Shuttle hours more than 10% away from the crew, set to the crew median", len(off)))

    # 0 hours means the launch failed or the value was never entered.
    none = df["hours_mission"] < 1
    df["hours_mission"] = df["hours_mission"].mask(none)
    log.append(("Mission hours near zero (accident, abort or not entered), set to missing",
                int(none.sum())))

    over = df["eva_hrs_mission"] > df["total_eva_hrs"] + 0.5
    df["eva_hrs_mission"] = df["eva_hrs_mission"].mask(over)
    log.append(("Spacewalk hours larger than the career total, set to missing", int(over.sum())))

    # New columns
    df["mission_date"] = pd.to_datetime(df["year_of_mission"].astype(str) + "-01-01")
    df["mission_days"] = (df["hours_mission"] / 24).round(2)
    df["age_at_mission"] = df["year_of_mission"] - df["year_of_birth"]
    df["decade"] = (df["year_of_mission"] // 10 * 10).astype(str) + "s"
    df["country_group"] = np.where(
        df["nationality"].isin(["USA", "USSR/Russia"]), df["nationality"], "Other countries")
    df["sex"] = df["sex"].str.title()
    df["military_civilian"] = df["military_civilian"].str.title()
    df = df.rename(columns={"field21": "spacewalks",
                            "eva_hrs_mission": "spacewalk_hours",
                            "total_number_of_missions": "career_missions"})
    # Dropped: row counters, and career totals that do not match their own missions
    return df.drop(columns=["id", "number", "nationwide_number", "total_hrs_sum",
                            "total_eva_hrs", "hours_mission", "original_name"])


def clean_data(raw):
    """Return (clean dataframe, list of (step, how many cells or rows))."""
    log = []
    df = clean_general(raw, log)
    if {"year_of_mission", "hours_mission", "field21", "occupation"} <= set(df.columns):
        df = clean_astronauts(df, log)
    return df, log


# ---------------------------------------------------------------- column types
def column_types(df):
    """Sort columns into date, category and number so the app can adapt."""
    dates = [c for c in df if pd.api.types.is_datetime64_any_dtype(df[c])]
    numbers = [c for c in df if pd.api.types.is_numeric_dtype(df[c])
               and not pd.api.types.is_bool_dtype(df[c]) and df[c].nunique() > 2]
    categories = [c for c in df if c not in dates + numbers
                  and 2 <= df[c].nunique() <= 60]
    return {"date": dates, "number": numbers, "category": categories}


def choose(preferred, available, position=0):
    """Use the preferred column if it exists, else whatever is available."""
    if preferred in available:
        return preferred
    return available[min(position, len(available) - 1)] if available else None


LABELS = {"military_civilian": "Background"}


def label(col):
    return LABELS.get(col) or str(col).replace("_", " ").strip().capitalize()


# ---------------------------------------------------------------- filtering
def apply_filters(df, date_col=None, date_range=None, equals=None,
                  isin=None, ranges=None, search=""):
    """Return the rows that pass every filter. All charts use this one result.

    equals: {column: value}    dropdowns ("All" = no filter)
    isin:   {column: [values]} multi-selects (empty = no filter)
    ranges: {column: (low, high)} sliders
    """
    keep = pd.Series(True, index=df.index)
    if date_col and date_range and len(date_range) == 2:
        low, high = (pd.Timestamp(d) for d in date_range)
        keep &= df[date_col].between(low, high + pd.Timedelta(hours=23, minutes=59))
    for col, value in (equals or {}).items():
        if value != "All":
            keep &= df[col].astype(str) == value
    for col, values in (isin or {}).items():
        if values:
            keep &= df[col].astype(str).isin(values)
    for col, (low, high) in (ranges or {}).items():
        # Rows with a missing value stay in until the slider is actually moved
        if low > df[col].min() or high < df[col].max():
            keep &= df[col].between(low, high)
    words = search.lower().split()
    if words:
        cols = text_columns(df)
        text = df[cols].astype(str).agg(" ".join, axis=1).str.lower()
        for word in words:
            keep &= text.str.contains(word, regex=False)
    return df[keep]
