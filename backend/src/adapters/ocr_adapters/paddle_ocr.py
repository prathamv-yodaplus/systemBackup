


# Use PaddlePaddle for inference
from paddleocr import PaddleOCR
from pathlib import Path

IMAGE_PATH=Path(__file__).resolve().parent.parent.parent.parent /"test_data"/"DataSet"/"4654813229156698198_PAN_FRONT.jpg"
print(IMAGE_PATH)
print(IMAGE_PATH.exists())

ocr = PaddleOCR(
    lang="en",
    use_doc_orientation_classify=True,
    use_doc_unwarping=False,
    use_textline_orientation=True,
    engine="paddle_static",
    enable_mkldnn=False,
    # enable_hpi=True
)
result = ocr.predict(str(IMAGE_PATH))
for res in result:
    res.print()
    res.save_to_img("output")
    res.save_to_json("output")