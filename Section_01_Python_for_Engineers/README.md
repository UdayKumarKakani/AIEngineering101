# Section 1 — Python for Engineers

| Start here | |
|---|---|
| `python_basics/` | The lessons, one notebook per topic, in teaching order (see `python_basics/readme.md`) |
| `python_basics/21 - Project - Student Management Tool.ipynb` | Project: the Python Student Management Tool |
| `python_basics/OOP_Complete_Guide.ipynb` (+ `.pptx`) | OOP basics — classes, objects, inheritance |
| `python_extra_practice/` | A second set of notebooks on the same basics, with extra topics: recursion, lambdas, three parts on functions |

## Topics
1. Python fundamentals engineers actually use on the job
2. Data types, loops, functions, list comprehensions — notebooks 1–16
3. OOP basics — classes, objects, inheritance — `OOP_Complete_Guide.ipynb`
4. File handling — reading/writing JSON, CSV, TXT — notebooks 8 and 17
5. Virtual environments & dependency management (pip, venv, uv, Anaconda) — notebook 18
6. Writing clean, readable, production-style code — notebook 19
7. Exception handling & defensive programming — notebooks 9 and 20

**Project: Python Student Management Tool** — notebook 21.

## Running the notebooks
Use the course environment from the main README (`.venv`, Python 3.12) and open the notebooks from inside their folder,
so relative files (`demo.txt`, `packagedemo/`) are found.

Some cells fail **on purpose** to show an error (changing a tuple, a missing key, a wrong identifier), and some wait for
you to type (`input()`, `pdb`). The cells under "Task" are exercises for students. `15 - Packages` has two cells
for Google Colab only (mounting Google Drive).
