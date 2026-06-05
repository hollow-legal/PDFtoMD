from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ConversionResult:
    markdown: str
    output_path: Path
    pages_processed: int
    pages_via_vlm: int = 0


class BaseConverter(ABC):
    @abstractmethod
    def convert(self, input_path: Path, output_dir: Path, **kwargs) -> ConversionResult:
        ...

    @abstractmethod
    def supported_extensions(self) -> list[str]:
        ...
