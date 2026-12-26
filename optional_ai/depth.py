"""Optional relative-depth visualization using locally supplied Depth Anything V2 weights."""
from pathlib import Path
import argparse, json, hashlib
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("image",type=Path);p.add_argument("--model",type=Path,required=True);p.add_argument("--out",type=Path,default=Path("depth_output"));a=p.parse_args()
    if not a.model.is_dir():raise SystemExit("Supply a local depth model directory")
    import torch
    from PIL import Image
    from transformers import AutoImageProcessor,AutoModelForDepthEstimation
    image=Image.open(a.image).convert("RGB")
    processor=AutoImageProcessor.from_pretrained(str(a.model),local_files_only=True)
    model=AutoModelForDepthEstimation.from_pretrained(str(a.model),local_files_only=True).eval()
    with torch.no_grad():d=model(**processor(images=image,return_tensors="pt")).predicted_depth
    d=torch.nn.functional.interpolate(d.unsqueeze(1),size=(image.height,image.width),mode="bicubic",align_corners=False).squeeze()
    a.out.mkdir(parents=True,exist_ok=True)
    # Only visualization: normalized intensities are not physical dimensions.
    norm=((d-d.min())/(d.max()-d.min()).clamp_min(1e-8)*255).to(torch.uint8).cpu().numpy()
    Image.fromarray(norm).save(a.out/"relative-depth.png")
    (a.out/"metadata.json").write_text(json.dumps({"source_sha256":hashlib.sha256(a.image.read_bytes()).hexdigest(),"method":"local Depth Anything V2 compatible checkpoint","relative_only":True},indent=2))
    print("Relative-depth map saved; do not interpret pixel intensities as metric distances.")
if __name__=="__main__":main()
