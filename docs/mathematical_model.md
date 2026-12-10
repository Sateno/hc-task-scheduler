# Mathematical model

Time is indexed by integer slots in $[0,H)$. A task occupies the slots in $[s_i,e_i)$, so $e_i$ may equal $H$. For each task $i$, let $d_i$ be its duration, $r_i$ its release time, $l_i$ its hard latest finish, $q_i$ its soft due time, $w_i$ its positive priority weight, and $K_i$ its eligible stations. Station $k$ has a list of disjoint availability intervals $[a_{kw},b_{kw})$, where $w$ indexes a listed interval. Let $A$ be the set of precedence arcs.

For each task, choose integer start and end times $s_i,e_i$. A Boolean $x_{ikw}$ selects station $k$ and its availability interval $w$ for task $i$. Only eligible station-interval pairs that can accommodate the duration inside the hard window are kept. Each pair has an optional CP-SAT interval of length $d_i$ sharing $s_i$ and $e_i$, present when $x_{ikw}=1$.

The model enforces

$$
\begin{aligned}
\sum_{k,w} x_{ikw} &= 1 && \text{for each task } i, \\
r_i &\le s_i, \qquad e_i \le l_i && \text{for each task } i, \\
e_i &= s_i + d_i && \text{for each task } i, \\
x_{ikw} = 1 &\implies a_{kw} \le s_i,\quad e_i \le b_{kw}
&& \text{for each candidate pair}, \\
e_i &\le s_j && \text{for each } (i,j) \in A.
\end{aligned}
$$

The chosen optional interval enforces the duration equality. An empty choice set makes the model infeasible. `NoOverlap` on the optional intervals for each station enforces its capacity of one. With half-open intervals, a task may start exactly when another ends. Each task must fit inside one listed availability interval even when two intervals touch. Patient IDs carry no capacity constraint.

The objective is

$$
\min \sum_i w_i T_i, \qquad T_i = \max(0, e_i - q_i).
$$

Due times affect the objective only. The solver models $T_i$ with a maximum equality when tardiness is possible. It extracts the integer objective from the solved tardiness variables. The independent validator recomputes tardiness directly from the assignment end times.
