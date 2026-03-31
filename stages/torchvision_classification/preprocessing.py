import torch
from torchvision.models import get_weight

from stages.stage import Stage, log_phase
from utils.schemas import Query, StageModel, PipelineModel


class TorchVisionPreprocessFromWeights(Stage):
    """TorchVision stage for preprocessing. The preprocessing steps stem from the
    preprocessing pipeline associated with the pretrained weights of a TorchVision model.
    """

    def __init__(self, stage_config: StageModel, pipeline_config: PipelineModel):
        """Initialize the stage by parsing the stage configuration.

        Args:
            stage_config (_type_): Stage configuration, such as the TorchVision weight names
            to extract preprocessing steps from.
        """
        super().__init__(stage_config, pipeline_config)

        self._preprocess = None
        
        device_str = self.extra_config.get("device", "cuda" if torch.cuda.is_available() else "cpu")
        self._device = torch.device(device_str)

    @log_phase
    def prepare(self):
        """Load in the weights and the corresponding preprocessing pipeline"""
        super().prepare()

        weight_name = self.extra_config.get("weights", None)

        if weight_name is None:
            raise ValueError("Weight name is required.")

        weights = get_weight(weight_name)
        self._preprocess = weights.transforms().to(self._device)

    def run(self, query: Query) -> dict[int, Query]:
        
        # query.data is currently a list of [sample, label] pairs from DataLoader
        samples, labels = zip(*query.data)

        # Convert list to a single tensor and move to device immediately
        # Allows transformation to happen on GPU hardware
        inputs = torch.stack(samples).to(self._device)
        labels = torch.as_tensor(labels, device=self._device)
        
        # Vectorize the preprocessing
        preprocessed_inputs = self._preprocess(inputs)
    
        query.data = [preprocessed_inputs, labels]
        output = {idx: query for idx in self.output_queues}
        return output
