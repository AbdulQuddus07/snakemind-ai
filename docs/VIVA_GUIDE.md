# SnakeMind AI — Viva Defense Guide (25 Q&A)

1. **Why is A\* guaranteed to find an optimal path?**
   Because A\* expands nodes in order of $f(n) = g(n) + h(n)$ and uses an admissible heuristic ($h(n) \le h^*(n)$), it never overlooks a lower-cost path before expanding the goal.

2. **What is an admissible heuristic, and which one is the default here?**
   An admissible heuristic never overestimates the true minimum cost to reach the goal. On a 4-direction grid with unit step cost, **Manhattan distance** ($|x_1 - x_2| + |y_1 - y_2|$) is admissible and is the default in `algorithms/heuristics.py`.

3. **Are Euclidean and Chebyshev distances also admissible on a 4-direction grid?**
   Yes. Since $\max(|dx|, |dy|) \le \sqrt{dx^2 + dy^2} \le |dx| + |dy|$, both Chebyshev and Euclidean are always $\le$ Manhattan distance, though Manhattan is tighter and guides A\* with fewer expansions.

4. **How do BFS and A\* compare on an unweighted grid?**
   Both return paths of the exact same optimal length, which is verified in `tests/test_astar.py`. However, A\* uses $h(n)$ to focus toward the food and typically explores far fewer nodes than BFS.

5. **What is the difference between BFS and UCS?**
   BFS expands by shallowest step depth using a FIFO `deque` (optimal when every move costs 1). UCS expands by lowest cumulative path cost $g(n)$ using a min-heap (`heapq`), finding the cheapest path even when directional or cell move weights are non-uniform.

6. **Why is DFS not optimal?**
   DFS uses a LIFO stack and dives down the first unvisited branch until hitting the goal or a dead end. It returns the first valid path found, which can be much longer than the shortest path.

7. **Why is Greedy Best-First Search not optimal?**
   Greedy orders its priority queue solely by $h(n)$, ignoring $g(n)$ (distance already traveled). It can rush toward a wall obstacle and take a suboptimal detour.

8. **What are the time and space complexities of all 6 algorithms?**
   - **BFS**: Time $O(b^d)$, Space $O(b^d)$ (complete, optimal unweighted)
   - **DFS**: Time $O(b^m)$, Space $O(b \cdot m)$ (complete on finite grid, not optimal)
   - **UCS**: Time $O(b^{1 + \lfloor C^*/\epsilon \rfloor})$, Space same (complete, optimal)
   - **Greedy**: Time $O(b^m)$ worst case, Space $O(b^m)$ (complete with visited set, not optimal)
   - **A\***: Time $O(b^d)$ typical, Space $O(b^d)$ (complete, optimal with admissible $h$)
   - **Random**: Time $O(1)$ per step, Space $O(1)$ (neither complete nor optimal)

9. **Why is the shortest path to food not always the safest path?**
   Eating food inside a dead-end pocket or cutting off your own body can trap the snake with no escape route after eating. Shortest-path planners ignore future body positions once food is reached.

10. **How does the Safety Brain (`algorithms/safety.py`) prevent self-trapping?**
    Before committing to a path, `simulate_path()` executes the entire path on a cloned virtual `GameState` and `can_reach_tail()` runs a flood fill (`collections.deque`) from the virtual head to confirm the snake can still reach its tail (or win the board).

11. **What happens if no safe path to food exists?**
    `fallback_move()` first attempts to chase the snake's vacating tail via BFS. If the tail is also unreachable, it simulates each legal neighbor and moves into the neighbor with the largest reachable free area (`flood_fill`), or reports `boxed_in`.

12. **Why does `algorithms/safety.py` report `pathfinding_success`, `food_collected`, and `survival_success` separately?**
    So examiners can distinguish an algorithm finding a path (or failing) from whether the snake ate food or stayed alive using safety fallbacks.

13. **What is PEAS for SnakeMind AI?**
    - **Performance measure**: Score, food collected, survival steps, low nodes explored.
    - **Environment**: 2D grid with walls, obstacles, food, and the snake's own body.
    - **Actuators**: Step direction (`UP`, `DOWN`, `LEFT`, `RIGHT`).
    - **Sensors / Percepts**: Head, body coordinates, food, obstacles, grid bounds.

14. **How do State Space, Initial State, Goal Test, and Transition Model map to the code?**
    `GameState` holds the state, `GameEngine._build_state()` sets the seeded initial state, `next_head in state.food` is the goal test, and `GameEngine.step()` is the transition model.

15. **How is reproducibility guaranteed for the same seed?**
    Each `GameEngine` owns an isolated `random.Random(seed)` instance and sorts candidate cells deterministically before sampling, so two runs with the same seed and config generate identical boards and food sequences (`FR-07`).

16. **How do you handle vacating tails in collision detection and pathfinding?**
    When `pending_growth == 0`, the tail cell vacates on the same tick the head moves, so stepping onto the tail cell is legal (tested in `tests/test_collision.py`). When growing, the tail stays and colliding with it ends the game.

17. **Why did you use only the Python standard library instead of Flask or NumPy?**
    To satisfy `NFR-01` and `NFR-02`: the project runs offline on any machine with Python 3.10+ using `python run.py` with zero installation, and every line is transparent for viva explanation.

18. **How does the server avoid duplicate simulation loops when Start is clicked rapidly?**
    `SimulationController` in `simulation.py` guards `start()`, `pause()`, `resume()`, `stop()`, and `step()` with a `threading.RLock`, a `_stop_event` / `_wake_event`, and a monotonic `_loop_id` counter. `start()` checks `self._thread.is_alive()` under the lock before spawning.

19. **How do Pause, Resume, and Stop work without deadlocking?**
    `pause()` sets `_paused = True` under the lock so the loop waits without advancing another tick. `stop()` sets `_stop_event` and `_wake_event`, clears `_thread` under the lock, and calls `thread.join()` **outside** the lock so the worker thread never blocks trying to acquire the lock during shutdown.

20. **How does live update streaming work if SSE fails?**
    The browser connects via `EventSource("/api/stream")` backed by a `threading.Condition` in `SimulationController`. On error/disconnect, `web/app.js` automatically falls back to 200 ms short polling against `/api/state`.

21. **How is SQLite protected against SQL injection and concurrency errors?**
    All queries in `storage/db.py` use `?` placeholders (zero string interpolation of user values), `ORDER BY` columns are validated against an allowlist (`_SORT_COLUMNS`), `PRAGMA foreign_keys = ON` is enabled, and access is serialized with `threading.Lock` + `contextlib.closing`.

22. **How do you ensure Search X-ray matches the algorithm's actual execution?**
    Every search algorithm records its real `explored_order`, `frontier_snapshots`, `parent_map`, and `costs` (`g`, `h`, `f`) during execution, measured with `time.perf_counter()`. The browser plays back these recorded frames with zero client-side re-computation.

23. **How is the Level Editor validated?**
    Every placement, drag-move, rotation, and erase request calls `POST /api/place`, which runs `GameEngine`'s Python validation (`validate_food_placement`, `validate_obstacle_placement`, `validate_snake_placement`) and returns HTTP `400` on invalid moves.

24. **How do Algorithm Race and Benchmark keep comparisons fair?**
    `run_race()` executes up to 5 algorithms on identical cloned boards with the same seed. `run_benchmark()` runs `N` games per algorithm using deterministic seeds `seed + 0` through `seed + N - 1`.

25. **Why is the browser kept as a thin client?**
    All game rules, search algorithms, safety checks, metrics, and persistence live in Python (`engine/`, `algorithms/`, `analytics/`, `storage/`), while the browser only renders `<canvas>` state and sends HTTP commands.
