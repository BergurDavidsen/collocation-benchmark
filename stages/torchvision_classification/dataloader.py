import os
from re import split
from turtle import width
import torch
from torch.utils.data import DataLoader
from torchvision.transforms import v2
from torchvision.models import get_weight
from torchvision.datasets import VisionDataset, wrap_dataset_for_transforms_v2

from stages.stage import Stage, log_phase
from utils.schemas import Query, StageModel, PipelineModel
from utils.component import get_component


class PreloadedDataset(VisionDataset):
    def __init__(self, dataset, transform=None):
        self.transform = transform
        self.data = []
        for data_point in dataset:
            x, y = data_point
            self.data.append((transform(x), y))

    def __getitem__(self, index):
        return self.data[index]

    def __len__(self):
        return len(self.data)


def transform_openimages(split):
    if split == "train":
        return v2.Compose(
            [
                weights.transform(),
                v2.RandomHorizontalFlip(),
                v2.ToTensor(),
            ]
        )
    else:
        return v2.Compose(
            [
                v2.RGB(),
                weights.transform(),
                v2.ToTensor(),
            ]
        )


class TorchVisionDataLoader(Stage):
    """This stage contains the Torch dataloading functionality with the possibility
    of prefetching and preprocessing the data.
    """

    def __init__(self, stage_config: StageModel, pipeline_config: PipelineModel):
        """Initialize the stage by parsing the stage configuration.

        Args:
            stage_config (dict): Stage configuration, such as batch size and number of workers.
        """
        super().__init__(stage_config, pipeline_config)

        dataset_cls = get_component(self.extra_config["dataset"]["component"])
        self._splits = self.extra_config["dataset"].get("split", ["val"])
        
        # 1. Determine the base transform
        transform_cls = self.extra_config["dataset"].get("transform", None)
        weights_name = self.extra_config["dataset"].get("weights", None)
                
        if transform_cls:
            # Use user-defined custom transform class
            base_transform = get_component(transform_cls)
            print(f"Transform: {transform_cls}")
        elif weights_name:
            # Use transforms associated with specific model weights
            base_transform = lambda x: get_weight(weights_name).transforms()

        else:
            # DEFAULT: Resize to 224 and convert to Tensor to allow batching
            # We use v2.Compose to ensure output is a Tensor/Image object
            base_transform = lambda x: v2.Compose([
                v2.Resize((224, 224)),
                v2.ToImage(),
                v2.ToDtype(torch.float32, scale=True) 
            ])
            
        # Get the size from config, default to '320' if not provided
        #dataset_size = self.extra_config["dataset"].get("size", "320")
    
        self._datasets: dict[str, VisionDataset] = {
            x: dataset_cls(
                root=os.path.join(os.getcwd(), "tmp", "imagenet"),
                split=x,
                #download=False,
                #size=dataset_size,
                transform=base_transform(x) if transform_cls else base_transform(None),
            )
            for x in self._splits
        }

        # if dataset_name.lower() == "openimages":
        #     for split in self._datasets:
        #         self._datasets[split] = wrap_dataset_for_transforms_v2(
        #             self._datasets[split], target_keys=["boxes", "labels", "image_id"]
        #         )

        self._batch_size = self.extra_config.get("batch_size", 1)
        self._dataloaders = {}
        self._dataloader_iter = None

    def get_dataset_splits(self) -> dict[str, int]:
        """Get the number of batches for each dataset split.

        Returns:
            dict[str, int]: Dictionary with number of batches for each dataset split
        """
        return {k: len(v) // self._batch_size for (k, v) in self._datasets.items()}

    def _preload_dataset(self) -> None:
        for key in self._datasets.keys():
            # get the old transform
            transform = self._datasets[key].transform
            # remove transform from preloading
            self._datasets[key].transform = None
            # add transform to cached dataset
            self._datasets[key] = PreloadedDataset(self._datasets[key], transform)

    def _custom_collate_fn(self, data):
        """Custom collate identity function, allowing us
        to perform preprocessing in a separate stage.
        """
        return data

    @log_phase
    def prepare(self):
        """Build the dataloaders."""
        super().prepare()

        # preload the dataset if necessary
        if self.extra_config.get("preload", False):
            self._preload_dataset()

        num_workers = self.extra_config.get("num_workers", 0)

        #use_pin_memory = torch.cuda.is_available()
        
        if self.extra_config.get("preprocess", True):
            self._dataloaders = {
                k: DataLoader(
                    v,
                    self._batch_size,
                    num_workers=num_workers,
                    shuffle=False,
                    drop_last=True,
                    #pin_memory=use_pin_memory
                )
                for (k, v) in self._datasets.items()
            }
        else:
            self._dataloaders = {
                k: DataLoader(
                    v,
                    self._batch_size,
                    num_workers=num_workers,
                    shuffle=False,
                    drop_last=True,
                    collate_fn=self._custom_collate_fn,
                    #pin_memory=use_pin_memory
                )
                for (k, v) in self._datasets.items()
            }

    def run(self, query: Query) -> dict[int, Query]:
        # torch.cuda.memory._record_memory_history()

        if query.batch == 0:
            self._dataloader_iter = iter(self._dataloaders[query.split])

        next_batch = next(self._dataloader_iter)
        query.data = next_batch

        output = {idx: query for idx in self.output_queues}
        
        # torch.cuda.memory._dump_snapshot("dataloader.pickle")

        return output
