"""A stand-in for your own image model. Replace the two functions' bodies.

    pip install fastapi uvicorn python-multipart pillow
    uvicorn model_server:app --port 9100
    VISION_SEGMENTER=http://localhost:9100/segment
    VISION_CLASSIFIER=http://localhost:9100/classify
"""
from fastapi import FastAPI, File, Form, UploadFile

app = FastAPI()


@app.post("/segment")
def segment(image: UploadFile = File(...), device: str = Form("")):
    # box = [x, y, width, height] as fractions of the image; label, text and
    # confidence are optional. label is a part class slug.
    return {"regions": [{"box": [0.25, 0.25, 0.5, 0.5], "confidence": 0.1}]}


@app.post("/classify")
def classify(image: UploadFile = File(...), candidates: str = Form("[]")):
    # image is one cropped region; candidates is a JSON list of class slugs.
    return {"label": "cooling_fan", "confidence": 0.1}
