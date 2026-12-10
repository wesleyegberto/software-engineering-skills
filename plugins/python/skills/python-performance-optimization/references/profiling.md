# Profiling and benchmarking tools

| Question | Tool |
|----------|------|
| Which functions burn CPU? | `cProfile` (deterministic, adds overhead) |
| Which line in a hot function? | `line_profiler` (`@profile`, `kernprof -l -v script.py`) |
| Production / running process, no code change | `py-spy` (sampling, low overhead) |
| Who allocates memory / is it growing? | `tracemalloc` (stdlib), `memray`, `memory_profiler` |
| Is change A faster than B? | `timeit`, `pytest-benchmark` |

## cProfile

```bash
python -m cProfile -o out.prof script.py
python -c "import pstats; pstats.Stats('out.prof').sort_stats('cumtime').print_stats(20)"
```

Sort by `cumtime` to find call trees, `tottime` to find hot leaf functions. Visualize with `snakeviz out.prof`.

## py-spy

```bash
py-spy top --pid 1234                      # live view
py-spy record -o flame.svg --pid 1234      # flamegraph
py-spy dump --pid 1234                     # current stacks (hung process)
py-spy record --native -- python script.py
```

May need `SYS_PTRACE` in containers.

## tracemalloc: find leaks

```python
import tracemalloc
tracemalloc.start(25)
before = tracemalloc.take_snapshot()
run_workload()
after = tracemalloc.take_snapshot()
for stat in after.compare_to(before, "lineno")[:10]:
    print(stat)
```

Take snapshots at steady state, repeat the workload, and look at what keeps growing. Common leaks: unbounded module-level caches/dicts, listeners never unregistered, closures holding large objects, `lru_cache` on methods (holds `self`).

## Benchmarking

```python
import timeit
timeit.timeit(lambda: f(data), number=1000)   # use repeat() and take min

def test_sort(benchmark):                       # pytest-benchmark
    result = benchmark(sorted, data)
```

`pytest --benchmark-compare --benchmark-autosave` to track regressions. Benchmark with realistic data sizes; warm up; run on a quiet machine; compare before/after in the same run.
