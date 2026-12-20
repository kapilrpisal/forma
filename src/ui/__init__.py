"""Forma application shell. One workspace per Streamlit session."""

import streamlit as st

from src.workspace import HistoryFull

from .builder import builder
from .common import ASSETS, go, heading, icon, link
from .explorer import explorer
from .export import export
from .importer import replace_workspace, upload
from .overview import overview, quality
from .review import review
from .studio import studio

PAGES = {
    "Upload": ("upload_file", upload),
    "Overview": ("space_dashboard", overview),
    "Data Explorer": ("table_view", explorer),
    "Rules": ("tune", builder),
    "Quality Report": ("fact_check", quality),
    "Cleaning Studio": ("auto_fix_high", studio),
    "Review Queue": ("inbox", review),
    "Export": ("ios_share", export),
}


@st.dialog("Clear workspace?")
def clear():
    st.write(
        "Release this session's file, configuration, changes and history. Download anything you need first."
    )
    if st.button("Clear and start over", type="primary"):
        replace_workspace()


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
            if st.button(
                "Clear workspace", icon=":material/delete_sweep:", width="stretch"
            ):
                clear()
        with st.expander("About Forma", icon=":material/info:"):
            st.caption(
                "Independent, AI-assisted project by Kapil Pisal, inspired by product standardization work encountered during an internship at a recommendation technology company. Use public or non-confidential data here. Files are processed on this server. Download results before refreshing."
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
            default=name == "Upload",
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
    w = state.get("workspace")
    if state.get("book") and (not w or state.book[0] != w.revision):
        del state["book"]
    sidebar(page)
    with st.container(key="shell", gap="small"):
        if page == "Upload":
            upload(w)
            return
        if not w:
            st.title(page, anchor=False)
            st.info("Upload a supplier file and confirm the column mapping to begin.")
            link("Upload catalogue", "Upload", "upload_file", True)
            return
        with st.container(horizontal=True, vertical_alignment="center", key="heading"):
            with st.container(width="stretch", key="pageTitle"):
                heading("Quality overview" if page == "Overview" else page, w)
            if page == "Rules":
                link("Preview cleaning", "Cleaning Studio", "auto_fix_high", True)
            elif page in ("Overview", "Quality Report"):
                with st.container(horizontal=True, width="content"):
                    link("Edit rules", "Rules", "tune")
                    link("Clean data", "Cleaning Studio", "auto_fix_high", True)
            elif page == "Data Explorer":
                link("Import data", "Upload", "upload_file", True)
            elif page == "Cleaning Studio":
                link("Review queue", "Review Queue", "arrow_forward", True)
            elif page == "Review Queue":
                link("Export results", "Export", "ios_share", True)
        if "notice" in state:
            st.success(state.pop("notice"))
        if w.report["overall"] is None:
            st.info(
                "Score unavailable. No enabled rules applied to these records. Use Rules to set up checks."
            )
        try:
            PAGES[page][1](w)
        except HistoryFull as error:
            st.warning(str(error))
