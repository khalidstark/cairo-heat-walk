# Operations-research formulations

## 1. Heat-penalised shortest path and the time/exposure Pareto front

Graph G=(N,E) is the OSM pedestrian network (1.70 M nodes, 1.9 M edges before de-duplication). For edge e:

* `t_e` = length_e / 1.3 m/s (minutes)
* `T_e` = mean 30 m summer-day LST p50 (Landsat 8/9, 2021-2025) sampled at both ends and midpoint (degC)
* `exc_e = max(0, T_e - 35)`: excess surface temperature above a 35 degC reference
* `x_e = t_e * exc_e`: exposure in degC-minutes

For an origin-destination pair (o,d) and a path P (set of edges) the bi-criteria problem is

    min_P ( T(P) = sum_{e in P} t_e ,  X(P) = sum_{e in P} t_e * exc_e )

Each P in the feasible set is a point (T, X). The Pareto front is the set of non-dominated points.
Weighted-sum scalarisation with weight lambda >= 0 gives

    min_P  sum_{e in P} t_e * (1 + lambda * exc_e / 10)

which is a standard shortest-path problem with non-negative costs, solved exactly by Dijkstra. Sweeping lambda
over {0, 0.25, 0.5, 1, 2, 4, 8, 16} traces the **supported** (convex-hull) part of the Pareto front. Unsupported
Pareto points (non-convex dents) can exist and would need a constrained shortest path (resource-constrained,
NP-hard in general, solved by Lagrangian relaxation or label-setting); we do not claim to find those.
The recommended "cool route" is the lambda-solution with the lowest exposure subject to a detour budget
`T(P) <= (1+delta) * T(P_fast)` (delta = 25 % in the app, user adjustable via the slider).

Because exposure is additive over edges and the cost is edge-additive, contraction of degree-2 nodes preserves the model
exactly, which is how the in-browser router (web/) keeps the graph small.

Implementation: `heat_layer/walkmodel.py` (scipy.sparse.csgraph Dijkstra on a local sub-graph), experiment `scripts/12_route_experiment.py`.

## 2. Shade / tree / e-bike hub siting: heat-weighted maximum coverage (MILP)

Sets: demand cells i in I (100 m cells with WorldPop population and built-up land), candidate sites j in J (a 200 m lattice
of demand cells), coverage sets N_j = {i : dist(i,j) <= R}, R = 400 m (about 5 min walk; Euclidean proxy).

Weights: `w_i = pop_i * max(0, LST50_i - 35)/10 * (1 - 0.5 * shade_i)`: heat-exposed residents (WorldPop 2020 modelled residents, not counted walkers), discounted where shade already exists. `shade_i` = building shade at 15:00 united with tree canopy from the Meta/WRI canopy height model (WorldCover where the canopy sample is missing). The 35 C reference and the 0.5 discount are assumed.

    max   sum_i w_i y_i
    s.t.  y_i <= sum_{j: i in N_j} x_j      for all i
          sum_j x_j <= K
          x_j in {0,1}, 0 <= y_i <= 1

y_i is continuous because y_i = 1 is only forced up by x; integrality of x is sufficient. Solved by HiGHS through PuLP
(relative gap 0.5 %). Baselines: greedy marginal-gain (a (1-1/e) approximation for monotone submodular maximisation),
top-K by catchment weight (no spacing), population-only MILP (ignores heat), random. Results in `outputs/siting_results.csv`.
A budget-constrained variant replaces `sum x_j <= K` by `sum c_j x_j <= B` with a cost per site type (tree grove, shade structure, e-bike hub).
