# Dar es Salaam (Tandale): every block, --civic structures (main)

|   block_id |   n_buildings |   block_k | outcome              | solved_on   | commit   |   spine_m |   spur_m |   flat_m |   lost_m2 |   flat_lost_m2 |   severe |   flat_severe |   share_k1 |   culvert_sites |   drains_crossed |   taps_in_row |   toilets_in_row |   locked_in_row | impacts_commit   |
|-----------:|--------------:|----------:|:---------------------|:------------|:---------|----------:|---------:|---------:|----------:|---------------:|---------:|--------------:|-----------:|----------------:|-----------------:|--------------:|-----------------:|----------------:|:-----------------|
|          0 |           860 |        10 | feasible, gap 92.7 % | Kaggle CPU  | 6c69317  |    nan    |   nan    |   nan    |    nan    |         nan    |      nan |           nan |   nan      |             nan |              nan |           nan |              nan |             nan | nan              |
|          1 |           248 |         4 | optimal              | laptop      | d53e1f5  |    899.1  |   642.49 |  1621.2  |    691.02 |        1087.8  |       14 |            15 |     0.9798 |               8 |                7 |             0 |                0 |               0 | cc4d2ca          |
|          2 |            93 |         3 | infeasible           | laptop      | d53e1f5  |    nan    |   nan    |   nan    |    nan    |         nan    |      nan |           nan |   nan      |             nan |              nan |           nan |              nan |             nan | nan              |
|          7 |           442 |         8 | feasible, gap 87.7 % | laptop      | d53e1f5  |    nan    |   nan    |   nan    |    nan    |         nan    |      nan |           nan |   nan      |             nan |              nan |           nan |              nan |             nan | nan              |
|         12 |           113 |         4 | optimal              | laptop      | d53e1f5  |    368.81 |   323.1  |   666.8  |    311.89 |         527.96 |       13 |            17 |     1      |               0 |                0 |             0 |                0 |               0 | cc4d2ca          |
|         16 |           103 |         3 | optimal              | laptop      | d53e1f5  |    202.03 |   309.45 |   522.73 |    149.97 |         280.6  |        3 |             9 |     1      |               0 |                0 |             0 |                0 |               0 | cc4d2ca          |
|         21 |            37 |         3 | optimal              | laptop      | d53e1f5  |     36.07 |   173.21 |   210.71 |     35.38 |          70.09 |        2 |             2 |     0.973  |               1 |                1 |             0 |                0 |               0 | cc4d2ca          |
|         22 |            32 |         3 | optimal              | laptop      | d53e1f5  |     81.89 |    80.3  |   161.42 |     39.57 |          74.92 |        0 |             1 |     1      |               2 |                1 |             0 |                0 |               0 | cc4d2ca          |

# Lockout diagnostic (outcome per civic mode)

|   block_id | all        | structures           | none                 |   n_locked_structures |
|-----------:|:-----------|:---------------------|:---------------------|----------------------:|
|          0 | infeasible | feasible, gap 92.7 % | feasible, gap 93.0 % |                     9 |
|          1 | infeasible | optimal              | feasible, gap 0.2 %  |                     0 |
|          2 | infeasible | infeasible           | optimal              |                     1 |
|          7 | infeasible | feasible, gap 87.7 % | feasible, gap 87.9 % |                     4 |
|         12 | optimal    | optimal              | optimal              |                     1 |
|         16 | optimal    | optimal              | optimal              |                     0 |
|         21 | infeasible | optimal              | optimal              |                     1 |
|         22 | optimal    | optimal              | optimal              |                     0 |
