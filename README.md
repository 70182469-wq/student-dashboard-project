# People in Space: Data Visualization Dashboard

An interactive dashboard about everyone who went to space from 1961 to 2019.
One row is one person on one mission.

**Course:** Exploratory Data Analysis
**Instructor:** Ali Hassan Sherazi
**Student:** Mahnoor Javed (241201040)
**Live dashboard:** add your AWS link here

## Install and run

You need Python 3.10 or newer.

```bash
pip install -r requirements.txt
streamlit run app.py
```

The dashboard opens at http://localhost:8501.

## Dataset

| | |
|---|---|
| File | `data/astronauts.csv` (1,277 rows, 24 columns) |
| Authors | Mariya Stavnichuk and Tatsuya Corlett, 2020 |
| Original source | https://data.mendeley.com/datasets/86tsnnbv2w/1 |
| Downloaded from | https://github.com/rfordatascience/tidytuesday/tree/main/data/2020/2020-07-14 |
| License | CC BY 4.0 (free to use with credit) |

## Cleaning

All steps are in `filters.py` and listed in the app under **Data and cleaning**.

- Removed hidden characters inside names (`STS\xad100` became `STS-100`)
- Gave each spacecraft one spelling (`STS 51C`, `STS-51-C`) and fixed country typos (`Hungry`, `Malysia`)
- Merged 12 occupation labels into 6 roles
- Corrected 10 wrong flight years, found mainly by comparing shuttle crews
- Corrected 25 wrong flight durations. Example: the Soyuz MS-02 crew had 433 days, exactly 2.5 times the real 173
- Set impossible values to missing, such as 0 hours for launches that failed

**Known limits.** The data stops on 15 January 2020, so six people still in space then have
unfinished mission lengths. Some long missions use the landing year instead of the launch year.

## Main insights

1. **Missions became much longer.** The median was 7 days in the 1980s and 163 days in the 2010s, when most crews stayed on the ISS.
2. **The average is misleading.** The mean mission is 43 days but the median is 11, because a few very long stays pull the mean up.
3. **The Challenger accident is visible.** Records fell from 62 in 1985 to 16 in 1986 and 7 in 1987.
4. **Women are still a minority.** They are 64 of 564 astronauts (11%) and about 13% of the 2010s records.
5. **Crews got older.** The average age at mission rose from 36 in the 1960s to 47 in the 2010s.
6. **Most people fly again.** 364 of 564 astronauts (65%) flew at least twice.

## Filters

Year range, occupation, sex, background, nationality (multi-select), mission days, age, text
search and a reset button. All charts and cards use the same filtered table, so they update together.

## Files

```
app.py              page layout, filters and KPI cards
charts.py           10 required charts and 3 bonus charts
filters.py          loading, cleaning and filtering
data/               dataset with its original file name
notebooks/          exploratory data analysis
aws_setup.sh        installs and runs the dashboard on AWS EC2
DEPLOY.md           GitHub and AWS steps
```

To use another dataset, replace the CSV in `data/`. The app finds the date, category and number columns itself.
