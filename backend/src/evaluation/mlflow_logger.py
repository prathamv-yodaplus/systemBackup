import mlflow
from openai import OpenAI
import logging



logger = logging.getLogger(__name__)

mlflow.set_tracking_uri("http://localhost:5000")
mlflow.set_experiment("PaddleOCRv3")
mlflow.openai.autolog()
