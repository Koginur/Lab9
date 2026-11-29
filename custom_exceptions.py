"""
Модуль користувацьких винятків для діагностики оптичного трансивера SFP+.
Лабораторна робота № 9, варіант 4.
"""

import time


class OpticalModuleError(Exception):
    """Базовий виняток апаратно-програмних відмов трансивера SFP+."""

    def __init__(self, description: str, error_code: int = 2000) -> None:
        super().__init__(description)
        self.error_code = error_code
        self.logged_at = time.strftime("%Y-%m-%d %H:%M:%S")

    def __str__(self) -> str:
        return f"[SFP-ERR-{self.error_code}] ({self.logged_at}) {super().__str__()}"


class WavelengthMismatchError(OpticalModuleError):
    """Генерується при заданні непідтримуваної спектральної довжини хвилі."""

    def __init__(
        self,
        wavelength_nm: int,
        supported_channels: tuple[int, ...] = (850, 1310, 1550),
    ) -> None:
        self.wavelength_nm = wavelength_nm
        self.supported_channels = supported_channels
        details = (
            f"Недопустима довжина хвилі: {wavelength_nm} нм. "
            f"Підтримувані значення: {supported_channels} нм."
        )
        super().__init__(details, error_code=2001)


class OpticalPowerCriticalError(OpticalModuleError):
    """Генерується, якщо оптична потужність виходить за безпечний діапазон."""

    def __init__(
        self,
        power_dbm: float,
        min_dbm: float = -8.0,
        max_dbm: float = 0.5,
    ) -> None:
        self.power_dbm = power_dbm
        self.min_dbm = min_dbm
        self.max_dbm = max_dbm
        details = (
            f"Рівень оптичної потужності {power_dbm:.2f} дБм поза межами "
            f"[{min_dbm:.1f} .. {max_dbm:+.1f}] дБм."
        )
        super().__init__(details, error_code=2002)


class ModuleTemperatureError(OpticalModuleError):
    """Генерується при порушенні теплового режиму корпусу SFP+ модуля."""

    def __init__(
        self,
        temp_celsius: float,
        min_temp: float = 0.0,
        max_temp: float = 70.0,
    ) -> None:
        self.temp_celsius = temp_celsius
        self.min_temp = min_temp
        self.max_temp = max_temp
        details = (
            f"Температура трансивера {temp_celsius:.1f} °C виходить за межі "
            f"[{min_temp:.1f} .. {max_temp:.1f}] °C."
        )
        super().__init__(details, error_code=2003)