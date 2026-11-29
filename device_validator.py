"""
Система валідації параметрів оптичного трансивера SFP+ за парадигмою EAFP
із ланцюжками винятків (PEP 3134) та стендом оцінки відмовостійкості.
Лабораторна робота № 9, варіант 4.
"""

import time
from typing import Any

from custom_exceptions import (
    OpticalModuleError,
    WavelengthMismatchError,
    OpticalPowerCriticalError,
    ModuleTemperatureError,
)

SUPPORTED_WAVELENGTHS_NM = (850, 1310, 1550)
MIN_POWER_DBM = -8.0
MAX_POWER_DBM = 0.5
MIN_TEMP_C = 0.0
MAX_TEMP_C = 70.0


def validate_sfp_transceiver(params: dict[str, Any]) -> dict[str, int | float]:
    """
    Виконує багаторівневу перевірку конфігурації SFP+ модуля.
    Повертає нормалізований словник параметрів або збуджує виняток.
    """
    # Рівень 1: Перевірка цілісності структури вхідних даних
    required_fields = {"wavelength_nm", "optical_power_dbm", "temperature_c"}
    absent_fields = required_fields - set(params.keys())
    if absent_fields:
        raise KeyError(
            f"Неповний профіль трансивера; відсутні поля: {sorted(absent_fields)}"
        )

    # Рівень 2: Валідація довжини хвилі (підхід EAFP + ланцюжок винятків)
    try:
        raw_wl = params["wavelength_nm"]
        if isinstance(raw_wl, (bool, float)):
            raise TypeError(f"Неприпустимий тип {type(raw_wl).__name__} для довжини хвилі")
        wavelength = int(raw_wl)
    except (ValueError, TypeError) as err:
        raise OpticalModuleError(
            "Поле 'wavelength_nm' має бути подане як ціле число (нм).",
            error_code=2010,
        ) from err

    if wavelength not in SUPPORTED_WAVELENGTHS_NM:
        raise WavelengthMismatchError(wavelength, SUPPORTED_WAVELENGTHS_NM)

    # Рівень 3: Валідація оптичної потужності
    try:
        raw_power = params["optical_power_dbm"]
        if isinstance(raw_power, bool):
            raise TypeError("Логічний тип не може визначати потужність у дБм")
        power_dbm = float(raw_power)
    except (ValueError, TypeError) as err:
        raise OpticalModuleError(
            "Поле 'optical_power_dbm' не вдалося перетворити у дійсне число.",
            error_code=2011,
        ) from err

    if not (MIN_POWER_DBM <= power_dbm <= MAX_POWER_DBM):
        raise OpticalPowerCriticalError(power_dbm, MIN_POWER_DBM, MAX_POWER_DBM)

    # Рівень 4: Валідація робочої температури DDM
    try:
        raw_temp = params["temperature_c"]
        if isinstance(raw_temp, bool):
            raise TypeError("Логічний тип не може визначати температуру")
        temp_c = float(raw_temp)
    except (ValueError, TypeError) as err:
        raise OpticalModuleError(
            "Поле 'temperature_c' повинно містити числове значення температури.",
            error_code=2012,
        ) from err

    if not (MIN_TEMP_C <= temp_c <= MAX_TEMP_C):
        raise ModuleTemperatureError(temp_c, MIN_TEMP_C, MAX_TEMP_C)

    return {
        "wavelength_nm": wavelength,
        "optical_power_dbm": power_dbm,
        "temperature_c": temp_c,
    }


def execute_resilience_audit(scenarios: list[dict[str, Any]]) -> None:
    """
    Діагностичний стенд для тестування стійкості до збоїв (try-except-else-finally)
    та розрахунку коефіцієнта програмного відновлення P_recovery.
    """
    border = "=" * 88
    divider = "-" * 88

    print(border)
    print(f"{'АУДИТ ВІДМОВОСТІЙКОСТІ ОПТИЧНОГО ТРАНСИВЕРА SFP+':^88}")
    print(border)

    passed_count = 0
    recovered_count = 0
    total_count = len(scenarios)

    for index, cfg in enumerate(scenarios, start=1):
        print(f"\n[Кейс #{index:02d}] Вхідний профіль: {cfg}")
        try:
            clean_cfg = validate_sfp_transceiver(cfg)
        except WavelengthMismatchError as wl_err:
            recovered_count += 1
            print(f"  -> ПОМИЛКА СПЕКТРА: {wl_err}")
            print("  -> Відновлення: Активовано TX_DISABLE; порт переведено в резервний стан.")
        except OpticalPowerCriticalError as pwr_err:
            recovered_count += 1
            print(f"  -> ПОМИЛКА ПОТУЖНОСТІ: {pwr_err}")
            print("  -> Відновлення: Зафіксовано тривогу LOS/Overload; скориговано атенюацію.")
        except ModuleTemperatureError as tmp_err:
            recovered_count += 1
            print(f"  -> ТЕПЛОВА АНОМАЛІЯ: {tmp_err}")
            print("  -> Відновлення: Підвищено оберти кулерів шасі та знижено навантаження порту.")
        except OpticalModuleError as mod_err:
            recovered_count += 1
            print(f"  -> ЗАГАЛЬНА ПОМИЛКА МОДУЛЯ: {mod_err}")
            if mod_err.__cause__ is not None:
                cause_name = type(mod_err.__cause__).__name__
                print(f"  -> Першопричина (__cause__): {cause_name}: {mod_err.__cause__}")
        except KeyError as key_err:
            recovered_count += 1
            print(f"  -> ПОРУШЕННЯ СХЕМИ ДАНИХ (KeyError): {key_err}")
        else:
            passed_count += 1
            print(
                f"  -> ГОТОВНІСТЬ (OK): λ={clean_cfg['wavelength_nm']} нм, "
                f"P_tx={clean_cfg['optical_power_dbm']:.2f} дБм, "
                f"T={clean_cfg['temperature_c']:.1f} °C"
            )
        finally:
            print(f"  -> [FINALLY] Шину I2C/DDM для кейсу #{index:02d} коректно звільнено.")

    total_faults = total_count - passed_count
    p_recovery = (recovered_count / total_faults) if total_faults > 0 else 1.0

    print("\n" + border)
    print(f"{'ЗВЕДЕНІ ПОКАЗНИКИ НАДІЙНОСТІ':^88}")
    print(divider)
    print(f"  Перевірено конфігураційних профілів:      {total_count:>6d}")
    print(f"  Штатно активованих режимів (OK):          {passed_count:>6d}")
    print(f"  Загальна кількість нештатних ситуацій:    {total_faults:>6d}")
    print(f"  Успішно локалізованих та оброблених збоїв:{recovered_count:>6d}")
    print(f"  Коефіцієнт програмного відновлення (P):   {p_recovery * 100:>6.2f}%")
    print(border + "\n")


def main() -> None:
    test_profiles = [
        # 1. Штатна конфігурація (1310 нм, -2.4 дБм, 41.5 °C)
        {"wavelength_nm": 1310, "optical_power_dbm": -2.4, "temperature_c": 41.5},
        # 2. Непідтримувана довжина хвилі (наприклад, CWDM 1490 нм)
        {"wavelength_nm": 1490, "optical_power_dbm": -3.0, "temperature_c": 38.0},
        # 3. Затухання / критично низька оптична потужність (< -8.0 дБм)
        {"wavelength_nm": 850, "optical_power_dbm": -11.6, "temperature_c": 35.0},
        # 4. Перегрів SFP+ трансивера (> 70.0 °C)
        {"wavelength_nm": 1550, "optical_power_dbm": -0.5, "temperature_c": 78.4},
        # 5. Пошкоджений тип даних (перевірка ланцюжка винятків raise ... from ...)
        {"wavelength_nm": 1310, "optical_power_dbm": "SIGNAL_LOST", "temperature_c": 40.0},
        # 6. Неповна структура даних (відсутній ключ temperature_c)
        {"wavelength_nm": 850, "optical_power_dbm": -4.2},
    ]

    t_begin = time.perf_counter()
    execute_resilience_audit(test_profiles)
    duration_ms = (time.perf_counter() - t_begin) * 1000
    print(f"Тривалість виконання аудиту: {duration_ms:.3f} мс")


if __name__ == "__main__":
    main()