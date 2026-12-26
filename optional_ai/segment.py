"""Optional local model adapter. Supply locally-downloaded SAM 3 weights.
Not executed in the baseline MVP test environment. Never sends site data to an API.
"""
import argparse, hashlib, json
from pathlib import Path
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("image",type=Path);p.add_argument("--model",type=Path,required=True,help="Local SAM 3 model directory");p.add_argument("--out",type=Path,default=Path("model_output"));p.add_argument("--device",default="cpu");p.add_argument("--prompts",nargs="+",default=["ramp","staircase","doorway","handrail","toilet","corridor"]);a=p.parse_args()
    if not a.model.is_dir():raise SystemExit("Provide an existing local model directory")
    import torch
    from PIL import Image, ImageDraw
    from transformers import Sam3Model, Sam3Processor
    model=Sam3Model.from_pretrained(str(a.model),local_files_only=True).to(a.device).eval()
    processor=Sam3Processor.from_pretrained(str(a.model),local_files_only=True)
    image=Image.open(a.image).convert("RGB")
    a.out.mkdir(parents=True,exist_ok=True); overlay=image.convert("RGBA")
    colors=[(64,140,96,100),(220,151,65,100),(82,125,170,100),(172,94,94,100)]
    records=[]
    for i,prompt in enumerate(a.prompts):
        inputs=processor(images=image,text=prompt,return_tensors="pt").to(a.device)
        with torch.no_grad():outputs=model(**inputs)
        result=processor.post_process_instance_segmentation(outputs,threshold=.5,mask_threshold=.5,target_sizes=inputs.get("original_sizes").tolist())[0]
        for j,(mask,box,score) in enumerate(zip(result["masks"],result["boxes"],result["scores"])):
            mask=Image.fromarray((mask.detach().cpu().numpy()>0).astype("uint8")*255)
            path=f"mask-{i}-{j}.png";mask.save(a.out/path)
            tint=Image.new("RGBA",image.size,colors[i%len(colors)]);overlay=Image.composite(Image.alpha_composite(overlay,tint),overlay,mask)
            xy=[float(v) for v in box.detach().cpu().tolist()];records.append({"prompt":prompt,"score":float(score),"box_xyxy":xy,"mask":path})
            dr=ImageDraw.Draw(overlay);dr.rectangle(xy,outline=colors[i%len(colors)][:3]+(255,),width=3);dr.text((xy[0],xy[1]),f"{prompt} {float(score):.2f}",fill="white",stroke_width=2,stroke_fill="black")
    overlay.convert("RGB").save(a.out/"segmentation.png")
    (a.out/"predictions.json").write_text(json.dumps({"source_sha256":hashlib.sha256(a.image.read_bytes()).hexdigest(),"model":"SAM 3 (local user-supplied)","status":"candidate detections, unverified","detections":records},indent=2))
    print(f"Saved {len(records)} model candidates. Upload the overlay as supplementary evidence; verify real measurements separately.")
if __name__=="__main__":main()
