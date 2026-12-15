import os
import time

import pandas as pd
import requests
import streamlit as st


URL = os.getenv('API_URL', 'http://localhost:8000')


def call(method, path, **kwargs):
    try:
        response = requests.request(method, URL + path, timeout=15, **kwargs)
        response.raise_for_status()
    except requests.RequestException as error:
        st.error('Не удалось получить ответ от сервиса: ' + str(error))
        st.stop()
    return response.json()


def predict(scenario, example_id):
    response = call(
        'POST', '/predict', json={'scenario': scenario, 'example_id': example_id}
    )
    for _ in range(60):
        row = call('GET', '/predictions/' + response['request_id'])
        if row['status'] != 'queued':
            if row['status'] == 'error':
                st.error(row['error'])
                st.stop()
            return row
        time.sleep(0.2)
    st.error('Обработчик не успел вернуть прогноз')
    st.stop()


st.set_page_config(page_title='LoginGuard', layout='wide')
st.title('LoginGuard')
st.sidebar.link_button('Swagger', 'http://localhost:8000/docs')
st.sidebar.link_button('Grafana', 'http://localhost:3000/d/loginguard')
st.sidebar.link_button('Airflow', 'http://localhost:8080')
page = st.radio(
    'Раздел',
    ['Проверка входа', 'История'],
    horizontal=True,
    label_visibility='collapsed',
)

if page == 'Проверка входа':
    examples = call('GET', '/examples')
    examples.sort(key=lambda x: -len(x['scenario']['history']))
    example = st.selectbox(
        'Аккаунт',
        examples,
        format_func=lambda x: x['account'] + ' · ' + x['login_at'][:10],
    )
    original = example['scenario']
    history = original['history']
    last = history[-1]
    left, right = st.columns([3, 2], gap='large')
    with left:
        st.subheader('Предыдущие входы')
        table = pd.DataFrame(
            history, columns=['time', 'country', 'device', 'browser', 'network', 'ip']
        )
        table['time'] = pd.to_datetime(table.time, unit='ms').dt.strftime('%d.%m %H:%M')
        table.columns = ['Дата', 'Страна', 'Устройство', 'Браузер', 'ASN', 'IP']
        st.dataframe(table, hide_index=True, use_container_width=True)
    with right:
        st.subheader('Новый вход')
        mode = st.radio(
            'Пример',
            ['Исходный', 'Как прошлый', 'Поездка', 'Другая сеть'],
            horizontal=True,
            label_visibility='collapsed',
        )
        login = original['login'].copy()
        errors = original['failures']
        if mode != 'Исходный':
            login = {**last, 'time': last['time'] + 3600000}
            errors = 0
        if mode in ['Поездка', 'Другая сеть']:
            if mode == 'Поездка':
                login['time'] += 86400000
            login.update(country='JP', network='999999', ip='192.0.2.1')
            if last['country'] == 'JP':
                login['country'] = 'DE'
        a, b = st.columns(2)
        key = example['id'] + mode
        for col, field, title, extra in [
            (a, 'country', 'Страна', ['NO', 'US', 'BR', 'DE', 'JP', 'GB', 'FR']),
            (b, 'device', 'Устройство', ['desktop', 'mobile', 'tablet']),
            (a, 'browser', 'Браузер', ['Chrome', 'Safari', 'Firefox', 'Edge']),
            (b, 'network', 'Сеть (ASN)', ['999999']),
        ]:
            values = [login[field]] + [row[field] for row in history] + extra
            login[field] = col.selectbox(
                title, list(dict.fromkeys(values)), key=key + field
            )
        with st.expander('IP, время и ошибки'):
            login['ip'] = st.text_input('IP', login['ip'], key=key + 'ip')
            minutes = (login['time'] - last['time']) / 60000
            gap = st.number_input(
                'Минут с прошлого входа', 0.0, value=minutes, key=key + 'time'
            )
            login['time'] = last['time'] + round(gap * 60000)
            errors = st.number_input(
                'Ошибок за час', 0, value=errors, key=key + 'errors'
            )
        if st.button('Проверить вход', type='primary'):
            row = predict(
                dict(login=login, history=history, failures=errors), example['id']
            )
            st.metric('Аномальность', f"{100*row['score']:.2f} / 100")
            st.caption('Модель ' + row['model_version'])
            if row['action'] == 'block':
                st.error(
                    'Временно заблокировать аккаунт до подтверждения личности'
                )
            elif row['action'] == 'code':
                st.warning('Запросить код подтверждения')
            else:
                st.success('Пропустить без кода')
        st.caption(
            'При смене страны от 95 баллов рекомендуем запросить код, от 99,9 балла предлагаем временную блокировку.'
        )

else:
    a, b, c = st.columns(3)
    df = pd.DataFrame(call('GET', '/predictions?limit=1000'))
    if df.empty:
        st.info('Запросов пока нет')
        st.stop()
    df = df[df.status == 'done'].copy()
    df['source'] = df.source.map({'manual': 'Ручной', 'historical': 'Из данных'})
    source = a.selectbox('Источник', ['Все', 'Ручной', 'Из данных'])
    decision = b.selectbox('Решение', ['Все', 'Пропустить', 'Код', 'Блокировка'])
    c.button('Обновить')
    if source != 'Все':
        df = df[df.source == source]
    df['action'] = df.action.map(
        {'allow': 'Пропустить', 'code': 'Код', 'block': 'Блокировка'}
    ).fillna('Архив')
    if decision != 'Все':
        df = df[df.action == decision]
    df['score'] = (df.score * 100).round(2)
    st.write(f'Входов {len(df)} · Проверок {df.verify.sum()}')
    counts = (
        pd.cut(
            df.score, range(0, 101, 10), include_lowest=True, labels=range(10, 101, 10)
        )
        .value_counts()
        .sort_index()
    )
    st.vega_lite_chart(
        counts.rename_axis('score').reset_index(name='logins'),
        dict(
            mark='bar',
            height=210,
            encoding=dict(
                x=dict(field='score', type='ordinal', title='Аномальность до'),
                y=dict(field='logins', type='quantitative', title='Входы'),
            ),
        ),
        key=str(tuple(counts)),
        use_container_width=True,
    )
    table = df[['created_at', 'score', 'action', 'source']]
    table.columns = ['Время', 'Балл', 'Решение', 'Источник']
    st.dataframe(table, hide_index=True, use_container_width=True)
