import sys
import os

# Add project root to Python path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import streamlit as st
from src.ui.dashboard import render_dashboard
from src.ui.journal import render_journal
from src.ui.update import render_update
from src.database.db_manager import DBManager

def main():
    st.set_page_config(page_title="Trading Journal", layout="wide")

    st.title("Journal & Dashboard")

    # Initialize DB
    if 'db' not in st.session_state:
        st.session_state.db = DBManager()

    # Tabs
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["Dashboard", "Journal", "업데이트", "Reports", "Configuration"])

    with tab1:
        render_dashboard(st.session_state.db)

    with tab2:
        render_journal(st.session_state.db)

    with tab3:
        render_update(st.session_state.db)

    with tab4:
        st.header("Reports")
        st.info("Coming soon...")

    with tab5:
        st.header("Configuration")
        st.info("Coming soon...")

if __name__ == "__main__":
    main()
