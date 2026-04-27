import torch
from stages.stage import Stage
from utils.schemas import Query


class SyntheticDataLoader(Stage):
    """
    Drop-in replacement for TorchVisionDataLoader.
    Generates synthetic ImageNet-shaped batches on GPU.
    """

    def __init__(self, stage_config, pipeline_config):
        super().__init__(stage_config, pipeline_config)

        self.batch_size = self.extra_config["batch_size"]
        self.device = torch.device("cuda")

        # IMPORTANT: mimic real dataloader structure
        self._datasets = {"val": None}
        self._batch_count = 1000  # arbitrary large number for loadgen looping

    # ---------------------------------------------------------
    # REQUIRED BY PIPELINE (fixes your crash)
    # ---------------------------------------------------------
    def get_dataset_splits(self) -> dict[str, int]:
        return {
            "val": self._batch_count
        }

    # ---------------------------------------------------------
    # REQUIRED STUB (kept for compatibility with framework)
    # ---------------------------------------------------------
    def _preload_dataset(self):
        pass

    def _custom_collate_fn(self, data):
        return data

    def prepare(self):
        super().prepare()
        # nothing to build

    # ---------------------------------------------------------
    # HOT PATH
    # ---------------------------------------------------------
    def run(self, query: Query) -> dict[int, Query]:

        x = torch.randn(
            self.batch_size,
            3,
            224,
            224,
            device=self.device,
            dtype=torch.float16
        )

        y = torch.randint(
            0,
            1000,
            (self.batch_size,),
            device=self.device,
            dtype=torch.long
        )

        query.data = (x, y)
        return {idx: query for idx in self.output_queues}