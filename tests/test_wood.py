import pytest
from pydantic import ValidationError
from app.calc_wood import TensionInput, calculate_wood_tension


def test_reference_example_1_normal():
    """
    Эталон 1:
    b=100 мм, h=200 мм, ослаблений нет -> A_net = 20000 мм²
    N = 100 кН -> σ = 100 000 / 20 000 = 5.0 МПа
    C24: ft0k = 14 МПа, kmod = 0.8, gamma_m = 1.3 -> ft0d = 0.8 * 14 / 1.3 = 8.6154 МПа
    CH = 5.0 / 8.6154 = 0.5804 <= 1.0 (OK)
    """
    data = TensionInput(
        n_kn=100.0,
        b_mm=100.0,
        h_mm=200.0,
        weakening_mm2=0.0,
        ft0k_mpa=14.0,
        kmod=0.8,
        gamma_m=1.3,
    )
    res = calculate_wood_tension(data)
    assert res.ok is True
    assert pytest.approx(res.ch, 0.001) == 0.5804


def test_reference_example_2_with_weakening_and_overload():
    """
    Эталон 2: С ослаблением болтовыми отверстиями и превышением несущей способности
    b=150 мм, h=150 мм (A = 22500 мм²), ослабление 4500 мм² -> A_net = 18000 мм²
    N = 180 кН -> σ = 180 000 / 18 000 = 10.0 МПа
    ft0d = 8.6154 МПа
    CH = 10.0 / 8.6154 = 1.1607 > 1.0 (Не прошло)
    """
    data = TensionInput(
        n_kn=180.0,
        b_mm=150.0,
        h_mm=150.0,
        weakening_mm2=4500.0,
        ft0k_mpa=14.0,
        kmod=0.8,
        gamma_m=1.3,
    )
    res = calculate_wood_tension(data)
    assert res.ok is False
    assert pytest.approx(res.ch, 0.001) == 1.1607


def test_validation_error_on_impossible_weakening():
    """Ослабление больше площади сечения должно отклоняться валидацией"""
    with pytest.raises(ValidationError):
        TensionInput(
            n_kn=10.0,
            b_mm=100.0,
            h_mm=100.0,
            weakening_mm2=15000.0,  # 15000 > 100*100
            ft0k_mpa=14.0,
            kmod=0.8,
            gamma_m=1.3,
        )