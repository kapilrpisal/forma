"""Forma application shell. One workspace per Streamlit session."""

import streamlit as st

from src.workspace import HistoryFull, Workspace

from .common import ASSETS, go, heading, icon, link
from .explorer import demo, explorer, replace_workspace, upload
from .export import export
from .overview import overview, quality
from .review import review
from .studio import studio

PAGES = {
    "Overview": ("space_dashboard", overview),
    "Data Explorer": ("table_view", explorer),
    "Quality Report": ("fact_check", quality),
    "Cleaning Studio": ("auto_fix_high", studio),
    "Review Queue": ("inbox", review),
    "Export": ("ios_share", export),
}


def new_demo():
    return Workspace(demo(), "Retail product catalogue", demo=True)


@st.dialog("Reload synthetic demo")
def confirm_demo():
    st.write(
        "This replaces the active catalogue and its session history with the original synthetic records."
    )
    if st.button("Load demo", type="primary"):
        replace_workspace(new_demo())


def sidebar(page):
    with st.sidebar:
        with st.container(key="brand"):
            st.html(
                f'<div class="brand">{icon("mark")}Forma</div><div class="product">Product data quality</div>'
            )
        with st.container(key="nav", gap="xxsmall"):
            st.html('<div class="eyebrow">WORKSPACE</div>')
            for i, (name, (symbol, _)) in enumerate(PAGES.items()):
                st.button(
                    name,
                    icon=f":material/{symbol}:",
                    key="selected" if page == name else f"nav{i}",
                    width="stretch",
                    on_click=go,
                    args=(name,),
                )
        with st.container(key="tools", gap="xxsmall"):
            st.html('<div class="eyebrow">DATASET</div>')
            if st.button(
                "Import catalogue", icon=":material/upload_file:", width="stretch"
            ):
                upload()
            if st.button("Reload demo", icon=":material/refresh:", width="stretch"):
                confirm_demo()
        with st.expander("About Forma", icon=":material/info:"):
            st.caption(
                "Product data quality and standardization by Kapil Pisal. Synthetic demo data is fictional. This server processes uploads in session memory. Avoid sensitive files. Download results before closing or refreshing."
            )


def run():
    state = st.session_state
    st.set_page_config(
        page_icon=":material/stacks:",
        layout="wide",
        initial_sidebar_state="auto",
    )
    pages = {
        name: st.Page(
            lambda name=name: render(name),
            title=f"{name} · Forma",
            url_path=name.lower().replace(" ", "-"),
            default=name == "Overview",
        )
        for name in PAGES
    }
    current = st.navigation(list(pages.values()), position="hidden")
    destination = state.pop("page", None)
    if destination and pages[destination].url_path != current.url_path:
        st.switch_page(pages[destination])
    current.run()


def render(page):
    state = st.session_state
    st.html(ASSETS / "style.css")
    if "workspace" not in state:
        with st.spinner("Checking the synthetic catalogue…"):
            state.workspace = new_demo()
    w = state.workspace
    if state.get("book") and state.book[0] != w.revision:
        del state["book"]
    sidebar(page)
    with st.container(key="shell", gap="small"):
        with st.container(horizontal=True, vertical_alignment="center", key="heading"):
            with st.container(width="stretch", key="pageTitle"):
                heading("Quality overview" if page == "Overview" else page, w)
            if page in ("Overview", "Quality Report"):
                with st.container(horizontal=True, width="content"):
                    link("Review queue", "Review Queue", "inbox")
                    link("Clean data", "Cleaning Studio", "auto_fix_high", True)
            elif page == "Data Explorer":
                if st.button(
                    "Import data", type="primary", icon=":material/upload_file:"
                ):
                    upload()
            elif page == "Cleaning Studio":
                link("Review queue", "Review Queue", "arrow_forward", True)
            elif page == "Review Queue":
                link("Export results", "Export", "ios_share", True)
        if "notice" in state:
            st.success(state.pop("notice"))
        if w.report["missing_required"]:
            st.warning(
                "Missing required fields · "
                + ", ".join(w.report["missing_required"])
                + ". Coverage is incomplete. Check mapping during import."
            )
        try:
            PAGES[page][1](w)
        except HistoryFull as error:
            st.warning(str(error))
