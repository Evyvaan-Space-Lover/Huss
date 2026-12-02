from openai import OpenAI
from config import API_KEY, BASE_URL, MODEL


class HussAI:

    def __init__(self):
        self.client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

    def respond(self, messages):

        response = self.client.chat.completions.create(model=MODEL, messages=messages, temperature=0.8)
        return response.choices[0].message.content