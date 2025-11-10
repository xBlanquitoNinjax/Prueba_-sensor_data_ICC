import random
from datetime import datetime
from shared.models import User

def generate_sensor_data(user):
    """Genera datos simulados del sensor basados en el perfil del usuario"""
    
    base_bpm = 70
    
    if user.heart_condition == 'taquicardia':
        base_bpm = random.randint(85, 100)
        variation = random.randint(-10, 25)
    elif user.heart_condition == 'bradicardia':
        base_bpm = random.randint(45, 60)
        variation = random.randint(-15, 10)
    elif user.heart_condition == 'arritmia':
        base_bpm = random.randint(50, 110)
        variation = random.randint(-30, 40)
    else:
        base_bpm = random.randint(60, 80)
        variation = random.randint(-10, 15)
    
    if random.random() < 0.15:
        if user.heart_condition == 'taquicardia':
            bpm = random.randint(130, 180)
        elif user.heart_condition == 'bradicardia':
            bpm = random.randint(30, 45)
        else:
            bpm = random.choice([random.randint(30, 45), random.randint(130, 180)])
    else:
        bpm = base_bpm + variation
    
    is_alert = check_alert_condition(bpm, user)
    
    return bpm, is_alert

def check_alert_condition(bpm, user):
    """Verifica si el BPM representa una condición de alerta"""
    if not user.max_safe_bpm or not user.min_safe_bpm:
        return bpm < 50 or bpm > 140
    
    return bpm < user.min_safe_bpm or bpm > user.max_safe_bpm

def get_alert_message(bpm, user):
    """Genera mensaje de alerta específico según la condición"""
    if bpm < user.min_safe_bpm:
        return f"ALERTA: Bradicardia detectada ({bpm} BPM). Valor por debajo del límite seguro ({user.min_safe_bpm} BPM)"
    elif bpm > user.max_safe_bpm:
        return f"ALERTA: Taquicardia detectada ({bpm} BPM). Valor por encima del límite seguro ({user.max_safe_bpm} BPM)"
    return None