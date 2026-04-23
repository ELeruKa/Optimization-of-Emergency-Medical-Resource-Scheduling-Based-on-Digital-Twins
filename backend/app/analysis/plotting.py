from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


def render_algorithm_compare_figures(
    run_id: str,
    metric_rows: list[dict],
    curve_rows: list[dict],
    hv_curve_rows: list[dict],
) -> tuple[str | None, str | None, str | None]:
    """Render thesis-ready figures from algorithm comparison result rows."""
    if not metric_rows:
        return None, None, None

    df_metric = pd.DataFrame(metric_rows)
    df_curve = pd.DataFrame(curve_rows) if curve_rows else pd.DataFrame(columns=['algorithm', 'iteration', 'best_fitness'])
    df_hv = pd.DataFrame(hv_curve_rows) if hv_curve_rows else pd.DataFrame(columns=['algorithm', 'iteration', 'hypervolume'])
    if df_metric.empty:
        return None, None, None

    root = Path(__file__).resolve().parents[3]
    fig_dir = root / 'outputs' / 'figures'
    fig_dir.mkdir(parents=True, exist_ok=True)

    metric_fig_path = fig_dir / f'compare_{run_id}_metrics.png'
    convergence_fig_path = fig_dir / f'compare_{run_id}_convergence.png'
    hv_fig_path = fig_dir / f'compare_{run_id}_hypervolume.png'

    _plot_metric_dashboard(df_metric, metric_fig_path, run_id)
    _plot_convergence(df_curve, convergence_fig_path, run_id)
    _plot_hypervolume_curves(df_hv, hv_fig_path, run_id)

    return str(metric_fig_path), str(convergence_fig_path), str(hv_fig_path)


def _plot_metric_dashboard(df: pd.DataFrame, out_path: Path, run_id: str) -> None:
    order = _algo_order(df['algorithm'].dropna().astype(str).tolist())
    df = df.copy()
    df['algorithm'] = df['algorithm'].astype(str)
    df = df.set_index('algorithm').reindex(order).reset_index()

    labels = [a.upper() for a in df['algorithm'].tolist()]
    x = range(len(labels))

    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    fig.suptitle(f'Algorithm Comparison Metrics ({run_id})', fontsize=13, fontweight='bold')

    axes[0, 0].bar(x, df['avg_response_min'], color='#2563eb')
    axes[0, 0].set_title('Average Response Time (min) - lower is better')
    axes[0, 0].set_xticks(list(x), labels)

    axes[0, 1].bar(x, df['max_response_min'], color='#1d4ed8')
    axes[0, 1].set_title('Max Response Time (min) - lower is better')
    axes[0, 1].set_xticks(list(x), labels)

    axes[1, 0].bar(x, df['utilization_ratio'], color='#16a34a', label='Utilization')
    axes[1, 0].bar(x, df['fairness_index'], color='#f59e0b', alpha=0.8, label='Fairness')
    axes[1, 0].set_title('Utilization / Fairness - higher is better')
    axes[1, 0].set_xticks(list(x), labels)
    axes[1, 0].legend(loc='best')

    # Use dual y-axes for fair visibility:
    # hypervolume is typically around 0~2, while optimize time is often 10^3 ms.
    # Plotting both on one axis makes HV visually disappear near zero.
    ax_hv = axes[1, 1]
    ax_time = ax_hv.twinx()
    hv_vals = pd.to_numeric(df['hypervolume'], errors='coerce').fillna(0.0)
    time_vals = pd.to_numeric(df['optimize_time_ms'], errors='coerce').fillna(0.0)

    hv_bars = ax_hv.bar(x, hv_vals, color='#7c3aed', alpha=0.85, width=0.55, label='Hypervolume')
    time_line, = ax_time.plot(
        x,
        time_vals,
        color='#ef4444',
        marker='o',
        linewidth=2,
        label='Optimize Time (ms)',
    )

    ax_hv.set_title('HV (higher) and Optimize Time (lower)')
    ax_hv.set_xticks(list(x), labels)
    ax_hv.set_ylabel('Hypervolume', color='#7c3aed')
    ax_time.set_ylabel('Optimize Time (ms)', color='#ef4444')

    if not hv_vals.empty:
        hv_max = float(hv_vals.max())
        ax_hv.set_ylim(0, max(0.1, hv_max * 1.25))

    # Merge legends from both axes.
    legend_handles = [hv_bars, time_line]
    legend_labels = ['Hypervolume', 'Optimize Time (ms)']
    ax_hv.legend(legend_handles, legend_labels, loc='best')

    for ax in axes.flat:
        ax.grid(axis='y', linestyle='--', alpha=0.25)

    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def _plot_convergence(df_curve: pd.DataFrame, out_path: Path, run_id: str) -> None:
    fig, ax = plt.subplots(figsize=(10, 6))
    fig.suptitle(f'Convergence Curves ({run_id})', fontsize=13, fontweight='bold')

    if df_curve.empty:
        ax.text(0.5, 0.5, 'No convergence data', ha='center', va='center', transform=ax.transAxes)
    else:
        df_curve = df_curve.copy()
        df_curve['algorithm'] = df_curve['algorithm'].astype(str)
        df_curve['iteration'] = pd.to_numeric(df_curve['iteration'], errors='coerce')
        df_curve['best_fitness'] = pd.to_numeric(df_curve['best_fitness'], errors='coerce')
        df_curve = df_curve.dropna(subset=['algorithm', 'iteration', 'best_fitness'])

        color_map = {
            'mopso': '#2563eb',
            'moga': '#16a34a',
            'woa': '#f59e0b',
        }
        for algo in _algo_order(df_curve['algorithm'].unique().tolist()):
            dfa = df_curve[df_curve['algorithm'] == algo].sort_values('iteration')
            if dfa.empty:
                continue
            ax.plot(
                dfa['iteration'],
                dfa['best_fitness'],
                label=algo.upper(),
                color=color_map.get(algo),
                linewidth=2.0,
            )

    ax.set_xlabel('Iteration')
    ax.set_ylabel('Representative Fitness (lower is better)')
    ax.grid(True, linestyle='--', alpha=0.3)
    ax.legend(loc='best')
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def _plot_hypervolume_curves(df_hv: pd.DataFrame, out_path: Path, run_id: str) -> None:
    fig, ax = plt.subplots(figsize=(10, 6))
    fig.suptitle(f'Hypervolume Curves ({run_id})', fontsize=13, fontweight='bold')

    if df_hv.empty:
        ax.text(0.5, 0.5, 'No hypervolume data', ha='center', va='center', transform=ax.transAxes)
    else:
        df_hv = df_hv.copy()
        df_hv['algorithm'] = df_hv['algorithm'].astype(str)
        df_hv['iteration'] = pd.to_numeric(df_hv['iteration'], errors='coerce')
        df_hv['hypervolume'] = pd.to_numeric(df_hv['hypervolume'], errors='coerce')
        df_hv = df_hv.dropna(subset=['algorithm', 'iteration', 'hypervolume'])

        color_map = {
            'mopso': '#2563eb',
            'moga': '#16a34a',
            'woa': '#f59e0b',
        }
        for algo in _algo_order(df_hv['algorithm'].unique().tolist()):
            dfa = df_hv[df_hv['algorithm'] == algo].sort_values('iteration')
            if dfa.empty:
                continue
            ax.plot(
                dfa['iteration'],
                dfa['hypervolume'],
                label=algo.upper(),
                color=color_map.get(algo),
                linewidth=2.2,
            )

    # User requirement:
    # X-axis: Iterations, Y-axis: Hypervolume.
    ax.set_xlabel('Iterations')
    ax.set_ylabel('Hypervolume')
    ax.grid(True, linestyle='--', alpha=0.3)
    ax.legend(loc='best')
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def _algo_order(items: list[str]) -> list[str]:
    preferred = ['mopso', 'moga', 'woa']
    seen: list[str] = []
    lowered = [str(x).lower() for x in items]
    for p in preferred:
        if p in lowered and p not in seen:
            seen.append(p)
    for x in lowered:
        if x not in seen:
            seen.append(x)
    return seen
