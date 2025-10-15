import streamlit as st
from collector import collect_scan
from utils import save_json, load_json, human_readable_size
from visualizations import plot_line, plot_multi_core, plot_top_processes_by_cpu, plot_disk_treemap, plot_network_lines, timeseries_df
from forecasting import prophet_forecast, linear_disk_forecast
from alerts import check_and_alert
from chatbot_agent import ask_chatbot
import pandas as pd
import json
import os

st.set_page_config(page_title="Capacity Advisor", layout="wide")

# --- Sidebar navigation
st.sidebar.title("Capacity Advisor")
page = st.sidebar.radio("Go to", ["Dashboard", "Forecasting", "LLM Chatbot", "Settings"])

# global session storage keys
if "scan_samples" not in st.session_state:
    st.session_state["scan_samples"] = []
if "forecast_results" not in st.session_state:
    st.session_state["forecast_results"] = {}

# --- Settings
with st.sidebar.expander("Alert & SMTP Settings", expanded=False):
    smtp_host = st.text_input("SMTP Host", value=os.getenv("SMTP_HOST",""))
    smtp_port = st.number_input("SMTP Port", value=int(os.getenv("SMTP_PORT",587)))
    smtp_user = st.text_input("SMTP User", value=os.getenv("SMTP_USER",""))
    smtp_pass = st.text_input("SMTP Password", value=os.getenv("SMTP_PASS",""), type="password")
    alert_email = st.text_input("Alert To Email", value=os.getenv("ALERT_TO",""))
    cpu_thresh = st.number_input("CPU % Threshold", value=85)
    mem_thresh = st.number_input("Memory % Threshold", value=90)
    disk_warn_days = st.number_input("Disk warning days threshold", value=30)
    if st.button("Save SMTP to Session"):
        st.session_state['smtp_config'] = {
            "smtp_host": smtp_host, "smtp_port": smtp_port, "smtp_user": smtp_user,
            "smtp_pass": smtp_pass, "to_email": alert_email
        }
        st.session_state['thresholds'] = {'cpu': cpu_thresh, 'memory': mem_thresh, 'disk_warning_days': disk_warn_days, 'disk': 90, 'network': 1000000000}
        st.success("SMTP & thresholds saved to session.")

# --- Dashboard page
if page == "Dashboard":
    st.title("Welcome to Capacity Advisor")
    st.markdown("Choose scan duration and interval, then click **Start Scan** to collect system metrics.")
    col1, col2, col3 = st.columns([1,1,1])
    with col1:
        duration_min = st.number_input("Duration (minutes)", min_value=1, max_value=1440, value=5)
    with col2:
        interval_sec = st.number_input("Interval (seconds)", min_value=1, max_value=3600, value=5)
    with col3:
        run_scan_btn = st.button("Start Scan")

    if run_scan_btn:
        st.info("Starting scan — this will sample system metrics for the requested duration.")
        duration_seconds = int(duration_min * 60)
        samples = collect_scan(duration_seconds, int(interval_sec))
        st.session_state["scan_samples"] = samples
        st.success(f"Scan complete. Collected {len(samples)} samples.")
        # offer download
        outpath = st.text_input("Save scan results as (path)", value=os.path.expanduser("~/capacity_scan.json"))
        if st.button("Save JSON to file"):
            save_json(outpath, samples)
            st.success(f"Saved to {outpath}")

    samples = st.session_state.get("scan_samples", [])

    if samples:
        # System Overview row
        st.header("System Overview")
        latest = samples[-1]
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("CPU (total %)", f"{latest['cpu']['total_percent']:.2f}%")
            core_count = len(latest['cpu'].get('per_core_percent', []))
            st.caption(f"Cores: {core_count}")
        with col2:
            st.metric("Memory %", f"{latest['memory']['percent']:.2f}%")
            st.caption(f"Used: {human_readable_size(latest['memory']['used'])} / {human_readable_size(latest['memory']['total'])}")
        with col3:
            # disk overview: use average percent
            disk_perc = 0
            if latest.get('disks'):
                disk_perc = sum(d['percent'] for d in latest['disks'])/len(latest['disks'])
            st.metric("Disk (avg %)", f"{disk_perc:.2f}%")
        with col4:
            st.metric("Network send/sec", human_readable_size(latest['network']['bytes_sent_per_s']))
            st.metric("Network recv/sec", human_readable_size(latest['network']['bytes_recv_per_s']))

        # CPU Performance Panel
        st.header("CPU Performance")
        st.plotly_chart(plot_multi_core(samples), use_container_width=True)
        df_cpu_ts = timeseries_df(samples, ['cpu','total_percent'])
        st.plotly_chart(plot_line(df_cpu_ts, "CPU Total % Over Time", "CPU %"), use_container_width=True)

        # Memory Utilization Panel
        st.header("Memory Utilization")
        df_mem = timeseries_df(samples, ['memory','percent'])
        st.plotly_chart(plot_line(df_mem, "Memory % Over Time", "Memory %"), use_container_width=True)
        st.plotly_chart(plot_top_processes_by_cpu(samples), use_container_width=True)

        # Disk Usage Panel
        st.header("Disk Usage & I/O")
        st.plotly_chart(plot_disk_treemap(samples), use_container_width=True)
        # Disk IO time series
        df_disk_read = timeseries_df(samples, ['disk_io','read_per_s'])
        df_disk_write = timeseries_df(samples, ['disk_io','write_per_s'])
        st.plotly_chart(plot_line(df_disk_read, "Disk Read bytes/sec", "Bytes/sec"), use_container_width=True)
        st.plotly_chart(plot_line(df_disk_write, "Disk Write bytes/sec", "Bytes/sec"), use_container_width=True)

        # Network Panel
        st.header("Network Activity")
        st.plotly_chart(plot_network_lines(samples), use_container_width=True)

        # Save / Download
        st.download_button("Download scan JSON", data=json.dumps(samples, indent=2), file_name="capacity_scan.json", mime="application/json")

# --- Forecasting page
elif page == "Forecasting":
    st.title("Forecasting & Predictive Insights")
    st.markdown("Upload a JSON scan file (or use last collected scan) and run forecasts for CPU, Memory, Disk, Network.")
    uploaded = st.file_uploader("Upload scan JSON", type=['json'])
    if uploaded:
        samples = json.load(uploaded)
    else:
        samples = st.session_state.get("scan_samples", [])
    if not samples:
        st.info("No scan data available. Run a scan on Dashboard or upload a JSON file.")
    else:
        st.write(f"Loaded {len(samples)} samples.")
        # forecasting controls
        with st.expander("Forecast Settings", expanded=True):
            cpu_periods = st.number_input("CPU forecast points (future points)", value=60)
            mem_periods = st.number_input("Memory forecast points", value=60)
            net_periods = st.number_input("Network forecast points", value=60)
            disk_predict_days = st.number_input("Disk predict horizon (days)", value=30)
            run_fc = st.button("Run All Forecasts")

        if run_fc:
            # CPU
            with st.spinner("Forecasting CPU using Prophet..."):
                cpu_fc = prophet_forecast(samples, ['cpu','total_percent'], periods=cpu_periods, freq='S')
                st.session_state['forecast_results']['cpu'] = cpu_fc
                st.success("CPU forecast ready.")
            # Memory
            with st.spinner("Forecasting Memory using Prophet..."):
                mem_fc = prophet_forecast(samples, ['memory','percent'], periods=mem_periods, freq='S')
                st.session_state['forecast_results']['memory'] = mem_fc
                st.success("Memory forecast ready.")
            # Network
            with st.spinner("Forecasting Network using Prophet..."):
                net_fc = prophet_forecast(samples, ['network','bytes_recv_per_s'], periods=net_periods, freq='S')
                st.session_state['forecast_results']['network'] = net_fc
                st.success("Network forecast ready.")
            # Disk linear forecast
            with st.spinner("Predicting Disk fill date..."):
                disk_fc = linear_disk_forecast(samples, partition_mountpoint=None, predict_days=disk_predict_days)
                st.session_state['forecast_results']['disk'] = disk_fc
                st.success("Disk prediction ready.")

            st.success("All forecasts complete.")
        # show results
        fc = st.session_state.get('forecast_results', {})
        if fc.get('cpu') is not None:
            st.subheader("CPU Forecast")
            st.plotly_chart(plot_line(fc['cpu'].rename(columns={'yhat':'y'}), "CPU Forecast (yhat)", "CPU %"), use_container_width=True)
        if fc.get('memory') is not None:
            st.subheader("Memory Forecast")
            st.plotly_chart(plot_line(fc['memory'].rename(columns={'yhat':'y'}), "Memory Forecast", "Memory %"), use_container_width=True)
        if fc.get('network') is not None:
            st.subheader("Network Forecast (bytes/sec)")
            st.plotly_chart(plot_line(fc['network'].rename(columns={'yhat':'y'}), "Network Forecast", "Bytes/sec"), use_container_width=True)
        if fc.get('disk') is not None:
            st.subheader("Disk Prediction")
            disk_data = fc['disk']
            if isinstance(disk_data, dict) and "predicted_full_date" in disk_data:
                days_needed = disk_data.get("days_needed", 0)
                predicted_date = disk_data.get("predicted_full_date", "N/A")
                trend_df = disk_data.get("trend_df", None)
                st.metric("Days until Disk Full (≈90%)", f"{days_needed:.1f} days")
                st.caption(f"Predicted full date: **{predicted_date}**")
                # --- Visualization (Plotly line chart for disk growth) ---
                if trend_df is not None and not trend_df.empty:
                    import plotly.express as px
                    fig = px.line(trend_df, x="ds", y="yhat", title="Disk Usage Forecast Trend (toward 90%)",
                                  labels={"ds": "Date", "yhat": "Disk Usage (%)"})
                    fig.add_hline(y=90, line_dash="dash", line_color="red", annotation_text="90% Threshold", annotation_position="top left")
                    st.plotly_chart(fig, use_container_width=True)
                # Optional progress indicator
                progress = max(0.0, min(1.0, (yhat_percent := (90 - days_needed) / 90)))
                st.progress(progress)
            else:
                st.info("No valid disk forecast data available.")


        # Alerts
        if st.button("Run Alerts Check"):
            thresholds = st.session_state.get('thresholds', {'cpu':85, 'memory':90, 'disk_warning_days':30, 'disk':90, 'network':1e9})
            smtp_conf = st.session_state.get('smtp_config', None)
            alerts = check_and_alert(fc, thresholds, smtp_conf)
            if alerts:
                st.warning("Alerts generated:\n" + "\n".join(alerts))
            else:
                st.success("No alerts detected.")

# --- LLM Chatbot page
elif page == "LLM Chatbot":
    st.title("Capacity Advisor Chatbot")
    st.markdown("Ask questions about your system and get recommendations tailored to your scan and forecast results.")
    user_q = st.text_area("Your question", height=120)
    if st.button("Ask"):
        samples = st.session_state.get("scan_samples", [])
        fc = st.session_state.get('forecast_results', {})
        # Create a short forecast summary
        forecast_summary = ""
        if fc.get('cpu') is not None:
            try:
                cpu_peak = float(fc['cpu']['yhat'].max())
                forecast_summary += f"CPU peak forecast: {cpu_peak:.2f}%\n"
            except Exception:
                pass
        if fc.get('memory') is not None:
            try:
                mem_peak = float(fc['memory']['yhat'].max())
                forecast_summary += f"Memory peak forecast: {mem_peak:.2f}%\n"
            except Exception:
                pass
        if fc.get('disk') is not None:
            try:
                forecast_summary += f"Disk prediction: {fc['disk']}\n"
            except Exception:
                pass
        if not user_q.strip():
            st.info("Please type a question.")
        else:
            with st.spinner("Getting response from LLM..."):
                answer = ask_chatbot(user_q, samples=samples, forecast_summary=forecast_summary)
                st.markdown("**Assistant:**")
                st.write(answer)

# fallback
else:
    st.write("Select a page from the sidebar.")
