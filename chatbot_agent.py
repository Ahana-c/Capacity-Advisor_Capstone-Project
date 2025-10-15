import os
import google.generativeai as genai
from utils import human_readable_size

# Configure Gemini API key (get one free at https://aistudio.google.com/app/apikey)
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

def summarize_scan_for_prompt(samples, top_n=5):
    if not samples:
        return "No scan data available."
    last = samples[-1]
    cpu = last.get('cpu', {})
    mem = last.get('memory', {})
    disks = last.get('disks', [])
    network = last.get('network', {})

    summary = []
    summary.append(f"Latest CPU total: {cpu.get('total_percent', 0):.2f}%")
    percore = cpu.get('per_core_percent', [])
    if percore:
        summary.append(f"Per-core: {', '.join([f'{p:.1f}%' for p in percore[:top_n]])}")
    summary.append(f"Memory: {mem.get('percent', 0):.2f}% "
                   f"(used {human_readable_size(mem.get('used', 0))} of {human_readable_size(mem.get('total', 0))})")
    disk_info = ", ".join([f"{d['mountpoint']}:{d['percent']}%" for d in disks[:top_n]])
    summary.append(f"Disks: {disk_info}")
    summary.append(f"Network send/recv rate: "
                   f"{human_readable_size(network.get('bytes_sent_per_s', 0))}/s , "
                   f"{human_readable_size(network.get('bytes_recv_per_s', 0))}/s")
    return "\n".join(summary)

def ask_chatbot(question, samples=None, forecast_summary=None):
    context = (
        "You are Capacity Advisor assistant. Use the provided system scan summary "
        "and forecast summary to answer the user's question and recommend optimization strategies."
    )
    scan_text = summarize_scan_for_prompt(samples) if samples else "No scan data."
    prompt = (
        f"{context}\n\nScan Summary:\n{scan_text}\n\n"
        f"Forecast Summary:\n{forecast_summary if forecast_summary else 'No forecast summary.'}\n\n"
        f"User Question: {question}"
    )

    model = genai.GenerativeModel("models/gemini-2.5-pro")
    response = model.generate_content(prompt)
    return response.text.strip()
