"""Load the exact same OCR pipeline as the HTTP runtime (engine from runtime_config.yaml)."""
import os
from pathlib import Path
os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")
import yaml
from pipeline import create_pipeline


def main():
    config = yaml.safe_load((Path(__file__).parent / "runtime_config.yaml").read_text(encoding="utf-8"))
    engine = create_pipeline(config)
    print(f"{engine.name} models ready.")


if __name__ == "__main__":
    main()
