# Local model adapters (optional, experimental)

Default PRISM is fully functional without AI weights: photo quality, measurements, rules and path calculation are real. Semantic vision and depth inference are optional offline tools and are **not claimed as tested** in the delivered runtime.

1. Obtain compatible local SAM 3 and Depth Anything V2 model weights through the official model distribution, accept applicable access terms, and follow each model license. Do not bundle the weights with a public repository.
2. Create a separate Python virtual environment and install `optional_ai/requirements.txt`. Choose PyTorch appropriate for your GPU or CPU. SAM 3 may need substantial memory; the adapter supports an explicit device.
3. Run:
   ```
   python optional_ai/segment.py static/assets/library.png --model /path/to/local/sam3 --device cpu --out model_output
   python optional_ai/depth.py static/assets/library.png --model /path/to/local/depth-anything-v2 --out depth_output
   ```
4. Inspect candidate masks/boxes, model scores and source-image SHA-256 in predictions.json. Import the generated PNG overlay through Survey → Evidence, then enter independently checked measurements. The model scores are not probabilities of accessibility.
5. A depth image is normalized relative depth. Physical distances require calibrated geometry and ground truth.
6. Model adapters use local_files_only and no hosted inference API. No model inference is executed by the standard web server; no fabricated model output is emitted.

API foundations: Hugging Face Transformers SAM 3 documentation https://huggingface.co/docs/transformers/main/en/model_doc/sam3 and Depth Anything documentation https://huggingface.co/docs/transformers/main/model_doc/depth_anything. Verify installed version support before inference.
