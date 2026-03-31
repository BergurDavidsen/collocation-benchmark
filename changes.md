# Current changes

In the `dataloader.py` I added a transform step to transform images into standard sizes so that the `TorchVisionPreprocessFromWeights` use them as tensors and utilize GPU hardware instead of CPU. The transform can be set and configured in the `pipeline_config``

In the `preprocessing.py` I added device management via the config to be able to use the GPU. I then changed the `prepare` function to transform the weights using the GPU. In the `run` function I changed it by converting the list of samples and label pair into tensors to be directly transformed on teh GPU instead of the CPU. I then vectorized the preprocessing.

This run was ran with *4 num_workers*. That is the only performance change in the config.

This run resulted in a runtime of *17.5 minutes*. These are the interesting stats:

|       |   system/SMI - GPU Util |   system/TOP - CPU Utilization |   system/TOP - Memory Usage GB |   system/TOP - Memory Utilization |
|:------|------------------------:|-------------------------------:|-------------------------------:|----------------------------------:|
| count |              1040       |                      1034      |                     1034       |                       1034        |
| mean  |                 5.23365 |                       103.255  |                       25.9294  |                          4.01025  |
| std   |                12.9558  |                        11.9819 |                        3.58484 |                          0.244655 |
| min   |                 0       |                         0      |                        4.4377  |                          0        |
| 25%   |                 0       |                        99      |                       27.0926  |                          4        |
| 50%   |                 3       |                       100      |                       27.0937  |                          4        |
| 75%   |                 5       |                       102      |                       27.095   |                          4.1      |
| max   |                96       |                       203      |                       27.107   |                          4.3      |

compared to another run, `id:2980b0239d0a46b7ac202b417e4d3afd`, that took *28 minutes* with these stats:

|       |   system/SMI - GPU Util |   system/TOP - CPU Utilization |   system/TOP - Memory Usage GB |   system/TOP - Memory Utilization |
|:------|------------------------:|-------------------------------:|-------------------------------:|----------------------------------:|
| count |              1757       |                      1746      |                     1746       |                       1746        |
| mean  |                 3.34661 |                       120.282  |                       35.0233  |                          8.08104  |
| std   |                10.8857  |                        84.3342 |                        2.41096 |                          0.510139 |
| min   |                 0       |                         0      |                        4.5142  |                          0        |
| 25%   |                 0       |                       107.225  |                       34.8983  |                          8.1      |
| 50%   |                 0       |                       110.9    |                       34.9348  |                          8.1      |
| 75%   |                 3       |                       112      |                       35.0145  |                          8.2      |
| max   |                96       |                      1029      |                       39.9883  |                          8.5      |

This change seems to have eliminated a lot of pythonic bottle-necking, as the memory utilization more efficient in the faster run.