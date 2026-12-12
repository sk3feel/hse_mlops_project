import math

from pydantic import BaseModel, Field, model_validator


class Login(BaseModel):
    time: int = Field(ge=0)
    country: str = Field(min_length=1)
    network: str
    ip: str
    device: str
    browser: str


class Scenario(BaseModel):
    history: list[Login] = Field(min_length=1, max_length=10)
    login: Login
    failures: int = Field(ge=0)

    @model_validator(mode='after')
    def check_time(self):
        times = [item.time for item in self.history] + [self.login.time]
        if times != sorted(times):
            raise ValueError('Нарушен порядок входов')
        return self


FEATURES = [
    'country',
    'network',
    'ip',
    'device',
    'browser',
    'gap',
    'countries_day',
    'ips_day',
    'failures',
]


def calculate(history, login, failures):
    values = []
    for key in FEATURES[:5]:
        count = sum(item[key] == login[key] for item in history)
        values.append(1 - count / len(history))
    gap = (login['time'] - history[-1]['time']) / 60000
    recent = [item for item in history if login['time'] - item['time'] <= 86400000]
    recent.append(login)
    countries = len({item['country'] for item in recent})
    ips = len({item['ip'] for item in recent})
    return values + [math.log1p(gap), countries, ips, failures]


def make_features(scenario):
    values = calculate(**scenario.model_dump())
    return dict(zip(FEATURES, values))
