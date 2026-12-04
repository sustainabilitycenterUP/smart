import os
import threading

import nltk
import numpy as np
import tensorflow as tf

from transformers import BertTokenizer, TFBertModel
from transformers.models.bert.modeling_tf_bert import TFBertMainLayer
from tensorflow.keras.preprocessing.sequence import pad_sequences


MODEL_PATH = os.getenv(
    "MODEL_PATH",
    "/models/sdgs_multiclass_16.h5"
)

MAX_LENGTH = 512
prediction_lock = threading.Lock()

print(f"Loading Elsevier SDG model from: {MODEL_PATH}")

if not os.path.isfile(MODEL_PATH):
    raise FileNotFoundError(
        f"Model tidak ditemukan: {MODEL_PATH}"
    )

tokenizer = BertTokenizer.from_pretrained(
    "bert-base-multilingual-uncased"
)

model = tf.keras.models.load_model(
    MODEL_PATH,
    compile=False,
    custom_objects={
        "TFBertModel": TFBertModel,
        "TFBertMainLayer": TFBertMainLayer,
    },
)

print("Elsevier SDG model loaded successfully.")
print("Model output:", model.output_shape)


def prepare_input(text):
    prepared_text = "[CLS] "

    for sentence in nltk.sent_tokenize(text):
        prepared_text += sentence + " [SEP] "

    tokens = tokenizer.tokenize(prepared_text)[:MAX_LENGTH]
    token_ids = tokenizer.convert_tokens_to_ids(tokens)

    input_ids = pad_sequences(
        [token_ids],
        maxlen=MAX_LENGTH,
        dtype="long",
        truncating="post",
        padding="post",
    )

    attention_masks = np.array(
        [
            [
                1 if token_id > 0 else 0
                for token_id in input_ids[0]
            ]
        ],
        dtype=np.int32,
    )

    return (
        tf.convert_to_tensor(input_ids),
        tf.convert_to_tensor(attention_masks),
    )


def classify_elsevier_local(text):
    input_ids, attention_masks = prepare_input(text)

    # Hindari beberapa thread menjalankan TensorFlow bersamaan.
    with prediction_lock:
        raw_output = model.predict(
            [input_ids, attention_masks],
            verbose=0,
        )

    if isinstance(raw_output, dict):
        raw_output = next(iter(raw_output.values()))

    if isinstance(raw_output, list):
        raw_output = raw_output[0]

    scores = np.asarray(raw_output).reshape(-1)

    if len(scores) != 16:
        raise RuntimeError(
            f"Expected 16 predictions, got {len(scores)}"
        )

    return {
        f"Goal {index + 1}": round(float(score) * 100, 2)
        for index, score in enumerate(scores)
    }
