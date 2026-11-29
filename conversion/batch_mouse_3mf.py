from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path
import re

from convert_mouse_3mf import convert


LOGITECH = {
    'signature-m650': 'Signature M650', 'precision-pro': 'Precision Pro',
    'pebble-mouse-2-m350s': 'Pebble Mouse 2 M350s', 'pebble-m350': 'Pebble M350',
    'mx-master': 'MX Master', 'mx-master-3s': 'MX Master 3S',
    'mx-vertical': 'MX Vertical', 'mx-master-3': 'MX Master 3', 'mx-ergo': 'MX ERGO',
    'mx-master-2s': 'MX Master 2S', 'mx-anywhere-3': 'MX Anywhere 3',
    'mx-anywhere-3s': 'MX Anywhere 3S', 'mx-anywhere-2s': 'MX Anywhere 2S',
    'marathon-mouse-m705': 'M705 Marathon', 'm570': 'M570', 'm720-triathlon': 'M720 Triathlon',
    'm525': 'M525', 'm535': 'M535', 'm510': 'M510', 'm340': 'M340', 'm317': 'M317',
    'm100': 'M100', 'm240': 'M240 Silent', 'lift': 'Lift', 'ergo-m575': 'ERGO M575',
    'g903-lightspeed': 'G903 LIGHTSPEED（早期版）', 'g900-chaos-spectrum': 'G900 Chaos Spectrum',
    'g903-hero': 'G903 LIGHTSPEED HERO', 'g703-lightspeed-with-hero-sensor': 'G703 LIGHTSPEED HERO',
    'g604-lightspeed': 'G604 LIGHTSPEED', 'g705': 'G705 LIGHTSPEED', 'g602': 'G602',
    'g603-lightspeed': 'G603 LIGHTSPEED', 'g600-mmo-gaming': 'G600', 'g502-x': 'G502 X',
    'g502-x-plus': 'G502 X PLUS', 'g502-proteus-spectrum': 'G502 Proteus Spectrum',
    'g502-hero': 'G502 HERO', 'g502-lightspeed': 'G502 LIGHTSPEED', 'g5': 'G5',
    'g403-prodigy-wireless': 'G403 Prodigy 无线版', 'g309-lightspeed': 'G309 LIGHTSPEED',
    'g403-hero': 'G403 HERO', 'g402-hyperion-fury': 'G402 Hyperion Fury',
    'g303-shroud-edition': 'G303 Shroud 版', 'g305-lightspeed': 'G304 LIGHTSPEED',
    'g300s': 'G300s', 'g203-lightsync': 'G102 LIGHTSYNC', 'g203-prodigy': 'G102 Prodigy',
    'g-pro-x-superlight': 'G PRO X SUPERLIGHT', 'g-pro-x-superlight-2': 'G PRO X SUPERLIGHT 2',
    'g-pro-wireless': 'G PRO WIRELESS', 'g-pro-hero': 'G PRO HERO', 'g-mx518-legendary': 'G MX518',
    'mx-ergo-supports': 'MX ERGO（带支撑）', 'g903': 'G903（STL 版）',
    'mx-master-master-2s': 'MX Master、MX Master 2S（共用 STL）',
    'g703': 'G703（STL 版）', 'g600': 'G600', 'g502-x-plus-supports': 'G502 X PLUS（带支撑）',
    'g502-supports': 'G502（带支撑）', 'g305': 'G304 LIGHTSPEED',
    'g-pro-wireless-superlight': 'G PRO X SUPERLIGHT', 'g-mx518': 'G MX518',
}

RAZER = {
    'viper-v3-pro': '毒蝰 V3 专业版', 'viper': '毒蝰', 'viper-v3-hyperspeed': '毒蝰 V3 极速版',
    'viper-v2-pro': '毒蝰 V2 专业版', 'viper-ultimate': '毒蝰终极版', 'viper-mini': '毒蝰迷你版',
    'viper-8khz': '毒蝰 8KHz', 'viper-mini-signature-edition': '毒蝰迷你 Signature Edition',
    'pro-click-mini': 'Pro Click Mini', 'pro-click': 'Pro Click', 'orochi-v2': '八岐大蛇 V2',
    'naga-x': '那伽梵蛇 X', 'nag2-pro': '那伽梵蛇 V2 专业版',
    'nag2-hyperspeed': '那伽梵蛇 V2 极速版', 'naga-trinity': '那伽梵蛇进化版', 'naga-pro': '那伽梵蛇专业版',
    'mamba-wireless': '曼巴眼镜蛇无线版', 'mamba-elite': '曼巴眼镜蛇精英版',
    'deathadder-v3-hyperspeed': '炼狱蝰蛇 V3 极速版', 'deathadder-v3': '炼狱蝰蛇 V3',
    'deathadder-v3-pro': '炼狱蝰蛇 V3 专业版', 'deathadder-v2': '炼狱蝰蛇 V2',
    'deathadder-v2-x-hyperspeed': '炼狱蝰蛇 V2 X 极速版', 'deathadder-essential': '炼狱蝰蛇标准版',
    'deathadder-v2-pro': '炼狱蝰蛇 V2 专业版', 'deathadder-v2-mini': '炼狱蝰蛇 V2 迷你版',
    'deathadder-elite': '炼狱蝰蛇精英版', 'cobra': '眼镜蛇', 'cobra-pro': '眼镜蛇专业版',
    'basilisk': '巴塞利斯蛇', 'basilisk-v3-x-hyperspeed': '巴塞利斯蛇 V3 X 极速版',
    'basilisk-x-hyperspeed': '巴塞利斯蛇 X 极速版', 'basilisk-v3': '巴塞利斯蛇 V3',
    'basilisk-v3-pro': '巴塞利斯蛇 V3 专业版', 'basilisk-ultimate': '巴塞利斯蛇终极版',
    'basilisk-v2': '巴塞利斯蛇 V2', 'basilisk-essential': '巴塞利斯蛇标准版',
    'atheris': '刺鳞树蝰', 'abyssus-essential': '幻目灵蛇',
    'basilisk-v3-and-pro': '巴塞利斯蛇 V3、V3 专业版（共用 STL）',
}


def name_for(source, brand):
    key = re.sub(r'[^a-z0-9]+', '-', source.stem.lower()).strip('-')
    if key == 'rs703':
        return '罗技 G703（RS703 改装外壳）'
    base = (LOGITECH if brand == '罗技' else RAZER)[key.split('-', 1)[1]]
    if source.suffix.lower() == '.stl' and '（' not in base:
        base += '（STL 版）'
    return f'{brand} {base}'


def batch():
    tasks = []
    original = Path('work/mouse-originals')
    archive = Path('work/mouse-archives')
    base = Path('outputs')
    for source_brand, out_brand in [('Logitech', '罗技'), ('Razer', '雷蛇')]:
        files = sorted((original / source_brand).iterdir())
        for source in files:
            if source.suffix.lower() in ('.glb', '.stl'):
                tasks.append((source, base / out_brand / (name_for(source, out_brand) + '.3mf')))
    tasks += [
        (archive / 'gpw4小狗' / 'g.obj', base / '罗技' / '罗技 G PRO X SUPERLIGHT 2c.3mf'),
        (archive / 'gpw5' / 'gpw5.obj', base / '罗技' / '罗技 G PRO X2 SUPERSTRIKE.3mf'),
        (Path('work/dav3-from-step-fine.stl'), base / '雷蛇' / '雷蛇 炼狱蝰蛇 V3（DAV3 CAD）.3mf'),
        (archive / 'razer-deathadder-v4-pro' / 'shubiao03.obj', base / '雷蛇' / '雷蛇 炼狱蝰蛇 V4 专业版.3mf'),
    ]
    if len(tasks) != len({target for _, target in tasks}):
        raise RuntimeError('Output file names collide')
    return tasks


if __name__ == '__main__':
    jobs = batch()
    print(f'{len(jobs)} jobs', flush=True)
    failures = []
    with ProcessPoolExecutor(max_workers=4) as pool:
        ids = {pool.submit(convert, source, output): source for source, output in jobs}
        for job in as_completed(ids):
            try:
                print(json.dumps(job.result(), ensure_ascii=False), flush=True)
            except Exception as error:
                failures.append((str(ids[job]), str(error)))
                print(f'ERROR {ids[job]} {error}', flush=True)
    if failures:
        raise SystemExit(1)
