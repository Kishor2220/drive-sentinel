"""Convert the audited official MiniVision PAD checkpoints to CPU ONNX.

This is a developer-only conversion tool.  The application never imports
PyTorch: it loads the resulting checked ONNX files with OpenCV DNN.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


SOURCE_REVISION = "b6d5f04ad78778917853b25c778acef6d5626d15"
CHECKPOINTS = (
    ("2.7_80x80_MiniFASNetV2.pth", "MiniFASNetV2", "a5eb02e1843f19b5386b953cc4c9f011c3f985d0ee2bb9819eea9a142099bec0"),
    ("4_0_0_80x80_MiniFASNetV1SE.pth", "MiniFASNetV1SE", "84ee1d37d96894d5e82de5a57df044ef80a58be2b218b5ed7cdfd875ec2f5990"),
)


def digest(path):
    hasher = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", required=True, type=Path, help="Checked-out upstream source containing src/.")
    parser.add_argument("--checkpoints", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    options = parser.parse_args()
    sys.path.insert(0, str(options.upstream))
    import torch
    from src.model_lib.MiniFASNet import MiniFASNetV1SE, MiniFASNetV2

    constructors = {"MiniFASNetV2": MiniFASNetV2, "MiniFASNetV1SE": MiniFASNetV1SE}
    options.out.mkdir(parents=True, exist_ok=True)
    report = {"source_revision": SOURCE_REVISION, "input": "BGR uint8 converted by ToTensor to CHW float32 0..255", "shape": [1, 3, 80, 80],
              "class_mapping": {"1": "real", "0": "spoof_unspecified", "2": "spoof_unspecified"}, "models": []}
    for name, model_name, expected in CHECKPOINTS:
        checkpoint = options.checkpoints / name
        if digest(checkpoint) != expected:
            raise SystemExit(f"SHA-256 mismatch for {name}")
        model = constructors[model_name](conv6_kernel=(5, 5)).eval()
        state = torch.load(checkpoint, map_location="cpu", weights_only=True)
        model.load_state_dict({key.removeprefix("module."): value for key, value in state.items()})
        sample = torch.randint(0, 256, (1, 3, 80, 80)).float()
        target = options.out / name.replace(".pth", ".onnx")
        with torch.no_grad(): reference = model(sample)
        torch.onnx.export(model, sample, target, input_names=["bgr_80"], output_names=["logits"], opset_version=17, dynamo=False)
        import cv2
        net = cv2.dnn.readNetFromONNX(str(target)); net.setInput(sample.numpy()); output = torch.tensor(net.forward())
        delta = float((reference - output).abs().max())
        if delta > 1e-4:
            target.unlink(missing_ok=True)
            raise SystemExit(f"ONNX parity failed for {name}: max abs delta {delta}")
        report["models"].append({"checkpoint": name, "checkpoint_sha256": expected, "onnx": target.name,
                                 "onnx_sha256": digest(target), "max_abs_logit_delta": delta})
    (options.out / "minifasnet-pad-provenance.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
