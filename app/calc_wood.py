from pydantic import BaseModel, Field, model_validator


class TensionInput(BaseModel):
    n_kn: float = Field(..., ge=0, description="Продольная сила N, кН")
    b_mm: float = Field(..., gt=0, description="Ширина сечения b, мм")
    h_mm: float = Field(..., gt=0, description="Высота сечения h, мм")
    weakening_mm2: float = Field(default=0.0, ge=0, description="Площадь ослаблений, мм²")
    ft0k_mpa: float = Field(..., gt=0, description="f_t,0,k нормативное сопротивление, МПа")
    kmod: float = Field(..., gt=0, description="Коэффициент k_mod")
    gamma_m: float = Field(..., gt=0, description="Коэффициент надежности по материалу γ_M")

    @model_validator(mode="after")
    def check_weakening(self):
        gross_area = self.b_mm * self.h_mm
        if self.weakening_mm2 >= gross_area:
            raise ValueError(
                f"Площадь ослаблений ({self.weakening_mm2} мм²) не может быть больше или равна площади сечения ({gross_area} мм²)"
            )
        return self


class CalcStep(BaseModel):
    name: str
    formula: str
    value: float
    unit: str


class TensionResult(BaseModel):
    ch: float
    ok: bool
    steps: list[CalcStep]


def calculate_wood_tension(data: TensionInput) -> TensionResult:
    """
    Расчёт по п. 7.1 СП 5.05.01-2021:
    σ_t,0,d = N / A_net ≤ f_t,0,d = k_mod * f_t,0,k / γ_M
    """
    # 1. Площадь нетто
    a_net = (data.b_mm * data.h_mm) - data.weakening_mm2

    # 2. Действующее напряжение σ = N / A_net (N переводим кН -> Н, результат в МПа = Н/мм²)
    sigma_t0d = (data.n_kn * 1000.0) / a_net

    # 3. Расчётное сопротивление f_t,0,d
    ft0d = (data.kmod * data.ft0k_mpa) / data.gamma_m

    # 4. Коэффициент использования сечения CH = σ / f
    ch = sigma_t0d / ft0d

    steps = [
        CalcStep(name="Площадь нетто", formula="A_net = b · h - A_ослаб", value=round(a_net, 2), unit="мм²"),
        CalcStep(name="Расчетное напряжение", formula="σ_t,0,d = N / A_net", value=round(sigma_t0d, 3), unit="МПа"),
        CalcStep(name="Расчетное сопротивление", formula="f_t,0,d = k_mod · f_t,0,k / γ_M", value=round(ft0d, 3), unit="МПа"),
        CalcStep(name="Коэффициент использования", formula="CH = σ_t,0,d / f_t,0,d", value=round(ch, 4), unit="—"),
    ]

    return TensionResult(
        ch=round(ch, 4),
        ok=ch <= 1.0,
        steps=steps
    )