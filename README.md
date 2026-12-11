# LoRaFind: пошук загубленого дрона по LoRa

![hero](renders/00_hero.png)

Маячок **TAG** (34×20×14 мм, ≈11 г, ≈$20: LoRa 868 МГц + GPS + LiPo 100 мА·год + зумер) і ручний пеленгатор **HUNTER** (ESP32-S3 + SX1262 + GPS + компас + знімна Yagi). Працює без живлення дрона, без мобільного зв'язку й інтернету.

| | |
|---|---|
| ![](renders/02_tag_exploded.png) | ![](renders/04_hunter_exploded.png) |

## Структура
- `cad/lorafind_cad.py`: параметрична модель (CadQuery). `python3 cad/lorafind_cad.py build` генерує STEP/STL
- `cad/render.py`: рендери зібраного й рознесеного виду (PyVista)
- `build/stl/`: деталі для 3D-друку (PETG, кнопки й ковпачки з TPU)
- `build/step/`: STEP окремих деталей і складань `LoRaFind_TAG_assembly.step`, `LoRaFind_HUNTER_assembly.step`
- `docs/form_answers.md`: опис для заявки TechExplorers
- `docs/technical.md`: архітектура, режими, енергобюджет, план на 8 тижнів, ризики
- `docs/bom.md`: компоненти й бюджет (≈ $221: 5 маячків + 1 пеленгатор)
- `docs/pitch.md`: пітч

## Друк
| Деталь | Матеріал | Шар | Заповнення |
|---|---|---|---|
| tag_bottom_shell, tag_lid (стінка 1 мм) | PETG (кришка помаранчева) або TPU 95A | 0.12 мм | 100% |
| hunter_bottom_shell, hunter_top_cover | PETG | 0.2 мм | 30% gyroid |
| yagi_boom, feed_block, clips | PETG | 0.2 мм | 40% |
| btn*, yagi_cap* | TPU 95A | 0.16 мм | 100% |

Ліцензія: CERN-OHL-S (апаратна частина), MIT (код).
