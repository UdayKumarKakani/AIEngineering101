# Python + DSA essentials for coding interviews

AI-engineering coding rounds are usually **practical Python** plus classic data-structure problems at easy–medium level.
Practise saying the approach and complexity *before* you code (rubric: `../interview_rubric.md`).

## Patterns to know
| Pattern | Python tools | Typical problems |
|---|---|---|
| Hash maps for counting / lookup | `dict`, `collections.Counter`, `defaultdict` | two-sum, anagrams, first unique |
| Two pointers / sliding window | indices, `while` | longest substring without repeats, pair sums in sorted arrays |
| Sorting + scanning | `sorted(key=...)` | merge intervals, meeting rooms |
| Stack | `list.append/pop` | valid brackets, next greater element |
| Queue / BFS | `collections.deque` | shortest path in a grid, level order |
| DFS / recursion | recursion, `set` for visited | islands, permutations |
| Heap | `heapq` | top-k frequent, k closest, merge k sorted lists |
| Binary search | `bisect` | search rotated array, first bad version |
| Dynamic programming | `functools.cache`, arrays | climbing stairs, coin change, edit distance |

## Practice set (AI-flavoured where possible)
| # | Problem | Hint | Target complexity |
|---|---|---|---|
| 1 | Count the 5 most frequent words in a list of support tickets | `Counter.most_common` or a heap | O(n log k) |
| 2 | Deduplicate near-identical messages (case and whitespace) keeping first occurrence | normalize, then a set | O(n) |
| 3 | Merge overlapping time intervals of agent shifts | sort by start, extend the last | O(n log n) |
| 4 | Split text into chunks of ≤ N characters without breaking words, with overlap | greedy over words | O(n) |
| 5 | Top-k most similar vectors to a query (lists of floats) | dot products + `heapq.nlargest` | O(n·d + n log k) |
| 6 | Reciprocal rank fusion of two ranked lists of ids | dict of scores, `1/(60 + rank)` | O(n log n) |
| 7 | Validate that every `[n]` citation in an answer is between 1 and k | regex + set | O(len) |
| 8 | Longest substring without repeating characters | sliding window + last-seen dict | O(n) |
| 9 | Valid parentheses / JSON bracket balance | stack | O(n) |
| 10 | LRU cache with get/put in O(1) (a response cache) | `OrderedDict` + `move_to_end` | O(1) |
| 11 | Rate limiter: allow N requests per user per minute | deque of timestamps per user | O(1) amortized |
| 12 | Number of islands in a grid | BFS/DFS with visited | O(rows·cols) |
| 13 | Edit distance between two strings (fuzzy label match) | DP table | O(m·n) |
| 14 | Kth largest element | heap of size k, or quickselect | O(n log k) |
| 15 | Group tickets by intent and return the count and average priority per intent | `defaultdict(list)` | O(n) |

## Sample solution (to set the bar for "readable Python")
```python
from collections import OrderedDict


class LRUCache:
    """Problem 10: an O(1) least-recently-used cache, like a response cache in front of an LLM."""

    def __init__(self, capacity: int):
        self.capacity = capacity
        self.items: OrderedDict[str, str] = OrderedDict()

    def get(self, key: str) -> str | None:
        if key not in self.items:
            return None
        self.items.move_to_end(key)          # mark as most recently used
        return self.items[key]

    def put(self, key: str, value: str) -> None:
        self.items[key] = value
        self.items.move_to_end(key)
        if len(self.items) > self.capacity:
            self.items.popitem(last=False)   # evict the least recently used
```
Talk through it: why `OrderedDict` (a hash map with order), the complexity of each operation, and edge cases
(capacity 0, updating an existing key).
