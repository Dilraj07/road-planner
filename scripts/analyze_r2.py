import pandas as pd
import numpy as np

def run_analytics():
    df = pd.read_csv('results/r2/exact_fronts.csv')
    exact = df[df.frontier_type == 'exact_epsilon'].copy()
    heur = df[df.frontier_type == 'heuristic_lambda'].copy()

    n_blocks = exact.groupby(['slum_name', 'block_id']).ngroups

    # Per-block trade-off analytics on exact fronts
    block_stats = []
    for (sname, bid), g in exact.groupby(['slum_name', 'block_id']):
        g = g.sort_values('n_hit')
        min_hit = g.iloc[0] # lowest displacement (H_min)
        max_hit = g.iloc[-1] # shortest length (H_max)
        
        h_min = min_hit.n_hit
        h_max = max_hit.n_hit
        l_at_min_hit = min_hit.length_m
        l_at_max_hit = max_hit.length_m
        
        delta_h = h_max - h_min
        delta_l = l_at_min_hit - l_at_max_hit
        pct_l_increase = (delta_l / l_at_max_hit * 100.0) if l_at_max_hit > 0 else 0.0
        pct_h_avoided = (delta_h / h_max * 100.0) if h_max > 0 else 0.0
        marginal_cost = (delta_l / delta_h) if delta_h > 0 else 0.0
        
        # What can you save at <= 5%, <= 10%, <= 20% length increase?
        saved_at_5pct = 0
        saved_at_10pct = 0
        saved_at_20pct = 0
        for _, row in g.iterrows():
            extra_pct = (row.length_m - l_at_max_hit) / l_at_max_hit * 100.0 if l_at_max_hit > 0 else 0.0
            saved = h_max - row.n_hit
            if extra_pct <= 5.0 and saved > saved_at_5pct:
                saved_at_5pct = saved
            if extra_pct <= 10.0 and saved > saved_at_10pct:
                saved_at_10pct = saved
            if extra_pct <= 20.0 and saved > saved_at_20pct:
                saved_at_20pct = saved
                
        block_stats.append({
            'slum_name': sname, 'block_id': bid,
            'n_buildings': min_hit.n_buildings,
            'n_inaccessible': min_hit.n_inaccessible,
            'h_min': h_min, 'h_max': h_max,
            'delta_h': delta_h, 'pct_h_avoided': pct_h_avoided,
            'l_short': l_at_max_hit, 'l_avoid': l_at_min_hit,
            'delta_l': delta_l, 'pct_l_increase': pct_l_increase,
            'marginal_cost': marginal_cost,
            'saved_at_5pct': saved_at_5pct,
            'saved_at_10pct': saved_at_10pct,
            'saved_at_20pct': saved_at_20pct,
            'pct_saved_at_5pct': (saved_at_5pct / h_max * 100.0) if h_max > 0 else 0.0,
            'pct_saved_at_10pct': (saved_at_10pct / h_max * 100.0) if h_max > 0 else 0.0,
            'pct_saved_at_20pct': (saved_at_20pct / h_max * 100.0) if h_max > 0 else 0.0,
            'n_pareto_points': len(g)
        })

    bs = pd.DataFrame(block_stats)
    print(f'Total exact points: {len(exact)}')
    print(f'Total heuristic points: {len(heur)}')
    print(f'Unique blocks evaluated: {n_blocks}')

    print('\n=== 1. DISPLACEMENT AVOIDANCE TRADE-OFF ===')
    has_tradeoff = bs.delta_h > 0
    print(f'Blocks with genuine trade-offs (delta_h > 0): {has_tradeoff.sum()} / {len(bs)} ({has_tradeoff.mean()*100:.1f}%)')
    print(f'Total structures hit in shortest plan (baseline): {bs.h_max.sum()}')
    print(f'Total structures hit in min-displacement plan: {bs.h_min.sum()}')
    print(f'Total structures saved by routing: {bs.delta_h.sum()} ({bs.delta_h.sum() / bs.h_max.sum() * 100:.1f}% reduction overall)')
    print(f'Mean structures hit (shortest): {bs.h_max.mean():.2f} (median: {bs.h_max.median():.1f})')
    print(f'Mean structures hit (min-displacement): {bs.h_min.mean():.2f} (median: {bs.h_min.median():.1f})')
    print(f'Average structures saved per block: {bs.delta_h.mean():.2f} (median: {bs.delta_h.median():.1f})')
    print(f'Mean % displacement avoided: {bs[bs.h_max > 0].pct_h_avoided.mean():.1f}% (median: {bs[bs.h_max > 0].pct_h_avoided.median():.1f}%)')

    print('\n=== 2. ROAD LENGTH COST OF AVOIDING DISPLACEMENT ===')
    print(f'Total shortest road length (m): {bs.l_short.sum():.1f} m')
    print(f'Total min-displacement road length (m): {bs.l_avoid.sum():.1f} m')
    print(f'Overall extra road length needed: {bs.delta_l.sum():.1f} m (+{bs.delta_l.sum() / bs.l_short.sum() * 100:.1f}%)')
    print(f'Mean extra road length % per block: {bs.pct_l_increase.mean():.1f}% (median: {bs.pct_l_increase.median():.1f}%)')
    print(f'Marginal cost per avoided structure (meters of new road per building saved):')
    print(f'  Median: {bs[has_tradeoff].marginal_cost.median():.1f} m / building')
    print(f'  Mean:   {bs[has_tradeoff].marginal_cost.mean():.1f} m / building')
    print(f'  P25:    {np.percentile(bs[has_tradeoff].marginal_cost, 25):.1f} m / building')
    print(f'  P75:    {np.percentile(bs[has_tradeoff].marginal_cost, 75):.1f} m / building')

    print('\n=== 3. BUDGET ELASTICITY / KNEE POINT (THE \"CHEAP\" AVOIDANCE) ===')
    tot_avoidable = bs.delta_h.sum()
    print(f'With <= 5% extra road length:')
    print(f'  Saves {bs.saved_at_5pct.sum()} buildings ({bs.saved_at_5pct.sum() / tot_avoidable * 100:.1f}% of all avoidable buildings)')
    print(f'  Mean reduction: {bs[bs.h_max > 0].pct_saved_at_5pct.mean():.1f}% of initial hits')
    print(f'With <= 10% extra road length:')
    print(f'  Saves {bs.saved_at_10pct.sum()} buildings ({bs.saved_at_10pct.sum() / tot_avoidable * 100:.1f}% of all avoidable buildings)')
    print(f'  Mean reduction: {bs[bs.h_max > 0].pct_saved_at_10pct.mean():.1f}% of initial hits')
    print(f'With <= 20% extra road length:')
    print(f'  Saves {bs.saved_at_20pct.sum()} buildings ({bs.saved_at_20pct.sum() / tot_avoidable * 100:.1f}% of all avoidable buildings)')
    print(f'  Mean reduction: {bs[bs.h_max > 0].pct_saved_at_20pct.mean():.1f}% of initial hits')

    print('\n=== 4. HEURISTIC VS EXACT OPTIMALITY ===')
    gaps = heur.opt_gap_pct.dropna()
    print(f'Total heuristic evaluations compared against exact: {len(gaps)}')
    pct_opt = 100.0 * (exact.status == 'Optimal').mean()
    print(f'Exact points proven optimal: {pct_opt:.1f}%')
    print(f'Median gap: {gaps.median():.2f}%')
    print(f'Mean gap: {gaps.mean():.2f}%')
    print(f'P75: {np.percentile(gaps, 75):.2f}%')
    print(f'P90: {np.percentile(gaps, 90):.2f}%')
    print(f'P95: {np.percentile(gaps, 95):.2f}%')
    print(f'Exactly optimal (0.00% gap): {(gaps == 0).mean()*100:.1f}%')
    print(f'Within <= 1.0% of optimal:   {(gaps <= 1.0).mean()*100:.1f}%')
    print(f'Within <= 2.0% of optimal:   {(gaps <= 2.0).mean()*100:.1f}%')
    print(f'Within <= 5.0% of optimal:   {(gaps <= 5.0).mean()*100:.1f}%')
    print(f'Within <= 10.0% of optimal:  {(gaps <= 10.0).mean()*100:.1f}%')

    print('\n=== 5. SOLVER RUNTIMES ===')
    exact_s = exact.solve_s.dropna()
    print(f'MILP solve time per point:')
    print(f'  Median: {exact_s.median():.2f} s')
    print(f'  Mean:   {exact_s.mean():.2f} s')
    print(f'  P90:    {np.percentile(exact_s, 90):.2f} s')
    print(f'  Max:    {exact_s.max():.2f} s')

if __name__ == '__main__':
    run_analytics()
