# Use PaddlePaddle for inference
from paddleocr import PaddleOCR
from pathlib import Path

IMAGE_PATH=Path(__file__).resolve().parent.parent.parent.parent /"test_data"/"RealDataSet"/"UniversalDocs"/"01_Commercial_invoice.jpg"

ocr = PaddleOCR(
    use_doc_orientation_classify=False,
    use_doc_unwarping=False,
    use_textline_orientation=False,
    engine="paddle",
)
result = ocr.predict(IMAGE_PATH)
for res in result:
    res.print()
    res.save_to_img("output")
    res.save_to_json("output")