"""People in Space: an interactive dashboard. Run with:  streamlit run app.py"""
import math

import matplotlib

matplotlib.use("Agg")

import streamlit as st

import charts
import filters as f

st.set_page_config(page_title="People in Space", page_icon="🚀", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 2.6rem; max-width: 1280px;}
.kpis {display: grid; grid-template-columns: repeat(auto-fit, minmax(138px, 1fr));
       gap: 12px; margin: .4rem 0 1rem;}
.kpi {background: #fff; border: 1px solid #e1e5ea; border-radius: 8px; padding: 14px 16px;}
.kpi .name {color: #5c6570; font-size: .88rem;}
.kpi .value {color: #0e3d7e; font-size: 1.75rem; font-weight: 650; line-height: 1.3;}
.kpi .note {color: #5c6570; font-size: .82rem; overflow-wrap: anywhere;}
</style>""", unsafe_allow_html=True)


# ---------------------------------------------------------------- data
@st.cache_data
def get_data():
    path = f.find_dataset()
    raw = f.load_raw(path)
    clean, log = f.clean_data(raw)
    return path.name, raw, clean, log


file_name, raw, data, clean_log = get_data()
types = f.column_types(data)
dates, cats, nums = types["date"], types["category"], types["number"]
is_space = "mission_days" in data.columns

if not cats or len(nums) < 2:
    st.error("This dataset needs at least one category column and two number columns.")
    st.stop()

# Default columns. With another dataset, the next suitable column is used instead.
date_col = dates[0] if dates else None
group_col = f.choose("country_group", cats)
role_col = f.choose("occupation", cats, 1)
box_col = f.choose("decade", cats, 1)
main_num = f.choose("mission_days", nums)
second_num = f.choose("age_at_mission", nums, 1)
third_num = f.choose("spacewalk_hours", nums, 2)
colors = charts.color_map(data, group_col)


# ---------------------------------------------------------------- filters
def reset_filters():
    for key in list(st.session_state):
        if key.startswith("flt_"):
            del st.session_state[key]


def number_slider(col):
    low, high = float(data[col].min()), float(data[col].max())
    if high - low > 10:          # whole-number steps are easier to use on wide ranges
        low, high = math.floor(low), math.ceil(high)
    return st.slider(f.label(col), low, high, (low, high), key=f"flt_num_{col}")


with st.sidebar:
    st.header("Filters")
    st.button("Reset all filters", on_click=reset_filters, width="stretch")

    search = st.text_input("Search", key="flt_search",
                           placeholder="Name, mission, country…" if is_space else "Any word")

    date_range = None
    if date_col:
        first, last = data[date_col].min(), data[date_col].max()
        only_years = (data[date_col].dropna().dt.dayofyear == 1).all()
        if only_years:
            years = st.slider("Year range", first.year, last.year,
                              (first.year, last.year), key="flt_year")
            date_range = (f"{years[0]}-01-01", f"{years[1]}-12-31")
        else:
            date_range = st.date_input("Date range", (first.date(), last.date()),
                                       first.date(), last.date(), key="flt_date")

    equals = {}
    dropdowns = [c for c in ("occupation", "sex", "military_civilian") if c in cats] or cats[:2]
    for col in dropdowns:
        options = ["All"] + sorted(data[col].astype(str).unique())
        equals[col] = st.selectbox(f.label(col), options, key=f"flt_cat_{col}")

    multi_col = f.choose("nationality", [c for c in cats if c not in dropdowns] or cats)
    isin = {multi_col: st.multiselect(
        f.label(multi_col), sorted(data[multi_col].astype(str).unique()),
        placeholder="All", key="flt_multi")}

    ranges = {col: number_slider(col) for col in dict.fromkeys([main_num, second_num])}

view = f.apply_filters(data, date_col, date_range, equals, isin, ranges, search)

# ---------------------------------------------------------------- header
if is_space:
    st.title("People in Space, 1961–2019")
    st.write("Who has travelled to space, how long they stayed, and how that changed from "
             "Gagarin to the space station era. One record is one person on one mission.")
else:
    st.title("Data dashboard")
    st.write(f"Explore **{file_name}** with the filters in the sidebar.")


# ---------------------------------------------------------------- KPI cards
def who(row_index):
    return view.loc[row_index, "name"] if "name" in view else ""


def kpi_cards():
    cards = [("Records", f"{len(view):,}", f"of {len(data):,} in total")]
    if is_space:
        cards.append(("Astronauts", f"{view['name'].nunique():,}",
                      f"from {view['nationality'].nunique()} nationalities"))
    days = view[main_num].dropna()
    if len(days):
        cards += [(f"Average {f.label(main_num).lower()}", f"{days.mean():,.1f}",
                   f"median {days.median():,.1f}"),
                  (f"Highest {f.label(main_num).lower()}", f"{days.max():,.1f}", who(days.idxmax())),
                  (f"Lowest {f.label(main_num).lower()}", f"{days.min():,.2f}", who(days.idxmin()))]
    second = view[second_num].dropna()
    if len(second):
        cards.append((f"Average {f.label(second_num).lower()}", f"{second.mean():,.1f}",
                      f"from {second.min():,.0f} to {second.max():,.0f}"))
    html = "".join(f'<div class="kpi"><div class="name">{a}</div><div class="value">{b}</div>'
                   f'<div class="note">{c}</div></div>' for a, b, c in cards)
    st.markdown(f'<div class="kpis">{html}</div>', unsafe_allow_html=True)


kpi_cards()
if view.empty:
    st.warning("No records match these filters. Widen a filter or press **Reset all filters**.")


def show(*figures):
    """Place charts side by side; Streamlit stacks them on small screens."""
    for column, figure in zip(st.columns(len(figures)), figures):
        column.pyplot(figure, width="stretch")


def pick(where, text, options, default, key):
    return where.selectbox(text, options, options.index(default), format_func=f.label, key=key)


# ---------------------------------------------------------------- page
tab_charts, tab_bonus, tab_data = st.tabs(["Dashboard", "Extra charts", "Data and cleaning"])

with tab_charts:
    with st.expander("Change what the charts show"):
        a, b, c = st.columns(3)
        num = pick(a, "Main number", nums, main_num, "opt_num")
        num_x = pick(b, "Scatter plot, horizontal", nums, second_num, "opt_x")
        num_y = pick(c, "Scatter plot, vertical", nums, third_num, "opt_y")

    st.subheader("Who flies")
    show(charts.pie_chart(view, group_col, colors), charts.count_plot(view, role_col))

    if date_col:
        st.subheader("Change over time")
        show(charts.line_chart(view, date_col, group_col, colors),
             charts.area_chart(view, date_col, group_col, colors))

    st.subheader("Spread and averages")
    show(charts.histogram(view, num), charts.bar_chart(view, role_col, num))
    show(charts.box_plot(view, box_col, num), charts.violin_plot(view, role_col, second_num))

    st.subheader("Relationships")
    left, middle, right = st.columns([1, 4, 1])
    middle.pyplot(charts.scatter_plot(view, num_x, num_y, group_col, colors), width="stretch")
    st.pyplot(charts.heatmap(view, nums), width="stretch")

with tab_bonus:
    bubble = charts.bubble_chart(view, role_col, second_num, main_num)
    if {"name", "mission_number"} <= set(data.columns):
        show(bubble, charts.funnel_chart(view, "name", "mission_number"))
    else:
        show(bubble)
    if st.toggle("Show pair plot (takes a few seconds)"):
        main = list(dict.fromkeys([second_num, main_num, third_num] + nums))
        st.pyplot(charts.pair_plot(view, main, group_col, colors), width="stretch")

with tab_data:
    st.subheader("Filtered records")
    st.dataframe(view, width="stretch", hide_index=True)
    st.download_button("Download filtered data (CSV)", view.to_csv(index=False).encode("utf-8-sig"),
                       "filtered_data.csv", "text/csv")
    st.subheader("What was cleaned")
    st.write(f"The file **{file_name}** has {raw.shape[0]:,} rows and {raw.shape[1]} columns.")
    st.table([{"Step": step, "Affected": f"{count:,}"} for step, count in clean_log])

if is_space:
    st.caption("Data: Stavnichuk & Corlett (2020), Astronaut database, Mendeley Data, "
               "doi:10.17632/86tsnnbv2w.1, CC BY 4.0. Covers missions before 15 January 2020.")
