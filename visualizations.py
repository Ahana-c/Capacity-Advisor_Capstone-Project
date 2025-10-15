import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
from utils import human_readable_size

def timeseries_df(samples, metric_path):
    """
    Build a pandas DataFrame with columns ['ds','y'] for a given metric path,
    metric_path is a path like ['cpu','total_percent'] or ['memory','percent'].
    """
    rows = []
    for s in samples:
        try:
            v = s
            for k in metric_path:
                v = v[k]
            rows.append({"ds": pd.to_datetime(s["timestamp"]), "y": float(v)})
        except Exception:
            continue
    if not rows:
        return None
    df = pd.DataFrame(rows)
    return df.sort_values('ds')

def plot_line(df, title, yaxis_title):
    if df is None or df.empty:
        return None
    fig = px.line(df, x='ds', y='y', title=title)
    fig.update_layout(yaxis_title=yaxis_title, xaxis_title='Time', margin=dict(l=40,r=10,t=50,b=30))
    return fig

def plot_multi_core(samples):
    """
    Create line chart per core.
    """
    import pandas as pd
    rows = []
    for s in samples:
        t = pd.to_datetime(s['timestamp'])
        cores = s.get('cpu', {}).get('per_core_percent', [])
        for i, c in enumerate(cores):
            rows.append({'ds': t, 'core': f'core_{i}', 'usage': c})
    if not rows:
        return None
    df = pd.DataFrame(rows)
    fig = px.line(df, x='ds', y='usage', color='core', title='Per-core CPU usage')
    fig.update_layout(yaxis_title='CPU %', xaxis_title='Time', legend_title='Core')
    return fig

def plot_top_processes_by_cpu(samples):
    import pandas as pd
    # use last sample
    if not samples: return None
    last = samples[-1]
    procs = last.get('processes', {}).get('top_cpu', [])
    if not procs: return None
    df = pd.DataFrame([{'pid': p['pid'], 'name': p.get('name',''), 'cpu': p.get('cpu_percent',0.0)} for p in procs])
    fig = px.bar(df, x='cpu', y='name', orientation='h', title='Top processes by CPU', labels={'cpu':'CPU %','name':'Process'})
    fig.update_layout(yaxis={'categoryorder':'total ascending'})
    return fig

def plot_disk_treemap(samples):
    # show latest partitions usage
    if not samples: return None
    last = samples[-1]
    disks = last.get('disks', [])
    if not disks: return None
    import pandas as pd
    df = pd.DataFrame([{'label': f"{d['mountpoint']} ({d['fstype']})", 'value': d['used'], 'total': d['total']} for d in disks])
    df['free'] = df['total'] - df['value']
    fig = px.treemap(df, path=['label'], values='value', title='Disk usage by partition',
                     hover_data={'value':True, 'total':True})
    return fig

def plot_network_lines(samples):
    df_sent = timeseries_df(samples, ['network', 'bytes_sent_per_s'])
    df_recv = timeseries_df(samples, ['network', 'bytes_recv_per_s'])
    if df_sent is None and df_recv is None:
        return None
    import pandas as pd
    df = pd.DataFrame()
    if df_sent is not None:
        df_sent = df_sent.rename(columns={'y':'sent'})
        df = df_sent if df.empty else df.merge(df_sent, on='ds', how='outer')
    if df_recv is not None:
        df_recv = df_recv.rename(columns={'y':'recv'})
        df = df.merge(df_recv, on='ds', how='outer') if not df.empty else df_recv
    df = df.sort_values('ds')
    fig = go.Figure()
    if 'sent' in df.columns:
        fig.add_trace(go.Scatter(x=df['ds'], y=df['sent'], mode='lines', name='Bytes Sent/s'))
    if 'recv' in df.columns:
        fig.add_trace(go.Scatter(x=df['ds'], y=df['recv'], mode='lines', name='Bytes Recv/s'))
    fig.update_layout(title='Network throughput (bytes/sec)', xaxis_title='Time')
    return fig
