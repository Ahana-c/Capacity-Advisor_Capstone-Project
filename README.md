
---

# Capacity Advisor and Resource Optimizer

**Capacity Advisor** is a Streamlit-based web application designed to monitor, forecast, and optimize resource usage in real-time. It provides dashboards, predictive analytics, email alerts, and an AI-powered chatbot to assist in decision-making.

---

## Table of Contents

* [Project Structure](#project-structure)
* [Features](#features)
* [Requirements](#requirements)
* [Setup & Installation](#setup--installation)
* [Running the Application](#running-the-application)
* [Usage Guide](#usage-guide)
* [Environment Variables](#environment-variables)
* [License](#license)

---

## Project Structure

```
capacity-advisor/
├── app.py               # Main Streamlit app
├── collector.py         # Resource scanning/collection logic
├── visualizations.py    # Dashboard plotting & visualization
├── forecasting.py       # Forecasting and predictive analytics
├── alerts.py            # SMTP/email alert functionality
├── chatbot_agent.py     # AI-powered LLM chatbot interface
├── utils.py             # Helper functions for data processing
├── requirements.txt     # Python dependencies
└── README.md            # Information and Instructions
```

---

## Features

* **Dashboard**: Visualize current resource utilization and trends.
* **Forecasting**: Predict future capacity requirements using time series models (Prophet).
* **AI Chatbot**: Ask questions about resource scans and forecasts using LLMs.
* **Email Alerts**: Configure SMTP to receive alerts on resource thresholds.
* **Interactive UI**: Fully implemented in Streamlit, no additional front-end frameworks needed.

---

## Requirements

* Python 3.10+
* Streamlit
* Prophet (may require build tools; see instructions below)
* OpenAI API key (for chatbot)

---

## Setup & Installation

1. **Create a virtual environment**

```bash
python -m venv venv
source venv/bin/activate   # Linux/Mac
venv\Scripts\activate      # Windows
```

2. **Install dependencies**

```bash
pip install -r requirements.txt
```

**Note**: Prophet may require build tools:

* **Windows**: Install Visual Studio Build Tools.
* **Linux**: Ensure `gcc`, `g++`, `make`, and `libpython-dev` are installed.

---

## Running the Application

```bash
streamlit run app.py
```

---

## Usage Guide

1. **Dashboard**

   * Set **Duration (min)** and **Interval (sec)**
   * Click **Start Scan** to collect resource data

2. **Forecasting**

   * Upload JSON generated from Dashboard if needed
   * Run forecasts to predict future resource usage

3. **LLM Chatbot**

   * Ask questions based on collected scan and forecasts

4. **Email Alerts**

   * Use the sidebar **Settings** to configure SMTP host, credentials, and recipient email
   * Alerts will trigger when thresholds are exceeded

---

## License

This project is licensed under the MIT License.

---
