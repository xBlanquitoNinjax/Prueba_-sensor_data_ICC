from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user, logout_user
from shared.models import db, User, Device, SensorData, LecturaPulsos
from shared.forms import MedicalDataForm, ProfileForm
from device_simulator import generate_sensor_data, check_alert_condition
from datetime import datetime, timedelta
import time

user_bp = Blueprint('user', __name__)

@user_bp.before_request
def restrict_to_user():
    if not current_user.is_authenticated or current_user.role != 'user':
        flash('Acceso denegado', 'danger')
        # ✅ CAMBIAR 'auth.login' por 'user_login'
        return redirect(url_for('user_login'))

# ✅ RUTA DASHBOARD MEJORADA CON FILTROS EN ESPAÑOL
@user_bp.route('/dashboard')
@login_required
def dashboard():
    # Parámetros de filtro - TODO EN ESPAÑOL
    filter_type = request.args.get('filter', 'todas')  # todas, alertas, normales
    limit = int(request.args.get('limit', 10))  # Límite de lecturas a mostrar
    
    # Mapear filtros a valores de BD
    filter_map = {
        'todas': None,
        'alertas': True,
        'normales': False
    }
    
    # Consulta base
    query = SensorData.query.filter_by(user_id=current_user.id)
    
    # Aplicar filtros
    if filter_type in filter_map and filter_map[filter_type] is not None:
        query = query.filter_by(is_alert=filter_map[filter_type])
    
    # Ordenar y limitar
    recent_data = query.order_by(SensorData.timestamp.desc()).limit(limit).all()
    
    # Estadísticas
    total_readings = SensorData.query.filter_by(user_id=current_user.id).count()
    alert_count = SensorData.query.filter_by(user_id=current_user.id, is_alert=True).count()
    
    return render_template('user/dashboard.html', 
                         recent_data=recent_data,
                         total_readings=total_readings,
                         alert_count=alert_count,
                         current_filter=filter_type,
                         current_limit=limit)

# ✅ RUTA PERFIL (FALTABA)
@user_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    form = ProfileForm(obj=current_user)
    
    if form.validate_on_submit():
        existing_user = User.query.filter(
            User.email == form.email.data, 
            User.id != current_user.id
        ).first()
        
        if existing_user:
            flash('El email ya está en uso por otro usuario', 'danger')
            return render_template('user/profile.html', form=form)
        
        current_user.username = form.username.data
        current_user.email = form.email.data
        
        if form.password.data:
            current_user.set_password(form.password.data)
        
        db.session.commit()
        flash('Perfil actualizado correctamente', 'success')
        return redirect(url_for('user.dashboard'))
    
    return render_template('user/profile.html', form=form)

# ✅ RUTA DATOS MÉDICOS (FALTABA)
@user_bp.route('/medical-data', methods=['GET', 'POST'])
@login_required
def medical_data():
    form = MedicalDataForm(obj=current_user)
    
    heart_conditions = [
        ('', 'Sin condición específica'),
        ('arritmia', 'Arritmia Cardíaca'),
        ('taquicardia', 'Taquicardia'),
        ('bradicardia', 'Bradicardia'),
        ('hipertension', 'Hipertensión'),
        ('cardiopatia', 'Cardiopatía Isquémica')
    ]
    form.heart_condition.choices = heart_conditions
    
    if form.validate_on_submit():
        current_user.weight = form.weight.data
        current_user.height = form.height.data
        current_user.age = form.age.data
        current_user.heart_condition = form.heart_condition.data
        
        current_user.calculate_safe_limits()
        
        db.session.commit()
        flash('Datos médicos guardados correctamente', 'success')
        return redirect(url_for('user.monitoring'))
    
    return render_template('user/medical_data.html', form=form)

# ✅ RUTA MONITOREO (FALTABA)
@user_bp.route('/monitoring')
@login_required
def monitoring():
    if not current_user.age or not current_user.weight:
        flash('Complete sus datos médicos primero para activar el monitoreo', 'warning')
        return redirect(url_for('user.medical_data'))
    
    # Obtener datos REALES iniciales para el gráfico
    time_ago = datetime.utcnow() - timedelta(minutes=10)
    historical_data = SensorData.query.filter(
        SensorData.user_id == current_user.id,
        SensorData.timestamp >= time_ago
    ).order_by(SensorData.timestamp.asc()).all()
    
    # Preparar datos iniciales para el chart
    initial_chart_data = {
        'labels': [data.timestamp.strftime('%H:%M:%S') for data in historical_data],
        'bpm': [data.bpm for data in historical_data],
        'alerts': [data.bpm if data.is_alert else None for data in historical_data]
    }
    
    return render_template('user/monitoring.html', 
                         chart_data=initial_chart_data,
                         max_safe_bpm=current_user.max_safe_bpm)

# ✅ RUTA API SENSOR DATA (FALTABA)
@user_bp.route('/api/sensor-data')
@login_required
def api_sensor_data():
    # ⚠️ CAMBIAR: En lugar de generar datos aleatorios, usar datos REALES
    time_ago = datetime.utcnow() - timedelta(minutes=10)
    
    # Obtener los datos históricos REALES
    historical_data = SensorData.query.filter(
        SensorData.user_id == current_user.id,
        SensorData.timestamp >= time_ago
    ).order_by(SensorData.timestamp.asc()).all()
    
    # Si hay datos reales, usar el MÁS RECIENTE
    if historical_data:
        latest_data = historical_data[-1]  # El más reciente
        bpm = latest_data.bpm
        is_alert = latest_data.is_alert
        print(f"📊 Usando dato REAL del sensor: {bpm} bpm")
    else:
        # Fallback: si no hay datos reales, generar aleatorio
        bpm, is_alert = generate_sensor_data(current_user)
        print(f"⚠️  No hay datos reales, usando temporal: {bpm} bpm")
        
        # Guardar el temporal solo si no hay datos reales
        sensor_data = SensorData(
            user_id=current_user.id,
            bpm=bpm,
            is_alert=is_alert
        )
        db.session.add(sensor_data)
        db.session.commit()
    
    # Preparar datos para el chart (usando TODOS los datos reales)
    chart_data = {
        'labels': [data.timestamp.strftime('%H:%M:%S') for data in historical_data],
        'bpm': [data.bpm for data in historical_data],
        'alerts': [data.bpm if data.is_alert else None for data in historical_data]
    }

    return jsonify({
        'current_bpm': bpm,
        'is_alert': is_alert,
        'max_safe': current_user.max_safe_bpm,
        'min_safe': current_user.min_safe_bpm,
        'chart_data': chart_data,
        'message': check_alert_condition(bpm, current_user) if is_alert else None
    })

# ✅ RUTA ELIMINAR CUENTA (FALTABA)
@user_bp.route('/delete-account', methods=['GET', 'POST'])
@login_required
def delete_account():
    if request.method == 'POST':
        confirm_username = request.form.get('confirm_username')
        if confirm_username != current_user.username:
            flash('El nombre de usuario no coincide', 'danger')
            return render_template('user/delete_account.html')
        
        if current_user.device_code:
            device = Device.query.filter_by(device_code=current_user.device_code).first()
            if device:
                device.is_used = False
        
        SensorData.query.filter_by(user_id=current_user.id).delete()
        
        user_id = current_user.id
        db.session.delete(current_user)
        db.session.commit()
        
        logout_user()
        flash('Tu cuenta ha sido eliminada correctamente. El dispositivo está disponible para nuevo uso.', 'info')
        return redirect(url_for('user_login'))
    
    return render_template('user/delete_account.html')

# ✅ RUTA REPORTE DE SALUD CON FILTROS EN ESPAÑOL
@user_bp.route('/health-report')
@login_required
def health_report():
    # Verificar que el usuario tenga datos médicos completos
    if not current_user.age or not current_user.weight or not current_user.height:
        flash('Complete sus datos médicos primero para ver su reporte de salud', 'warning')
        return redirect(url_for('user.medical_data'))
    
    # Parámetros de filtro - TODO EN ESPAÑOL
    filter_type = request.args.get('filter', 'todas')  # todas, alertas, normales
    days = int(request.args.get('dias', 7))  # 7, 30 días
    
    # Mapear filtros a valores de BD
    filter_map = {
        'todas': None,
        'alertas': True,
        'normales': False
    }
    
    # Calcular fecha de inicio según días seleccionados
    start_date = datetime.utcnow() - timedelta(days=days)
    
    # Consulta base
    query = SensorData.query.filter(
        SensorData.user_id == current_user.id,
        SensorData.timestamp >= start_date
    )
    
    # Aplicar filtros
    if filter_type in filter_map and filter_map[filter_type] is not None:
        query = query.filter_by(is_alert=filter_map[filter_type])
    
    # Obtener datos
    recent_data = query.order_by(SensorData.timestamp.desc()).all()
    
    # Resto del código...
    total_readings = len(recent_data)
    alert_readings = len([d for d in recent_data if d.is_alert])
    normal_readings = total_readings - alert_readings
    
    # Calcular porcentajes
    alert_percentage = (alert_readings / total_readings * 100) if total_readings > 0 else 0
    normal_percentage = (normal_readings / total_readings * 100) if total_readings > 0 else 0
    
    # Análisis de tendencia
    avg_bpm = sum([d.bpm for d in recent_data]) / total_readings if total_readings > 0 else 0
    
    # Generar mensaje personalizado
    health_message, health_tips = generate_health_analysis(
        recent_data, 
        current_user, 
        alert_percentage, 
        avg_bpm
    )
    
    return render_template('user/health_report.html',
                         recent_data=recent_data,
                         total_readings=total_readings,
                         alert_readings=alert_readings,
                         normal_readings=normal_readings,
                         alert_percentage=alert_percentage,
                         normal_percentage=normal_percentage,
                         avg_bpm=avg_bpm,
                         health_message=health_message,
                         health_tips=health_tips,
                         current_filter=filter_type,
                         current_days=days,
                         start_date=start_date)

# ✅ NUEVA RUTA: Eliminar historial de lecturas
@user_bp.route('/delete-readings', methods=['POST'])
@login_required
def delete_readings():
    # Eliminar todas las lecturas del usuario
    deleted_count = SensorData.query.filter_by(user_id=current_user.id).delete()
    db.session.commit()
    
    flash(f'Se eliminaron {deleted_count} lecturas de tu historial', 'success')
    return redirect(url_for('user.dashboard'))

# ✅ NUEVA RUTA: Eliminar lecturas antiguas (mantener últimas 100)
@user_bp.route('/cleanup-readings', methods=['POST'])
@login_required
def cleanup_readings():
    # Mantener solo las últimas 100 lecturas
    latest_readings = SensorData.query.filter_by(user_id=current_user.id)\
        .order_by(SensorData.timestamp.desc())\
        .limit(100)\
        .all()
    
    if latest_readings:
        # Obtener IDs de las lecturas a mantener
        keep_ids = [reading.id for reading in latest_readings]
        
        # Eliminar las demás
        deleted_count = SensorData.query.filter(
            SensorData.user_id == current_user.id,
            ~SensorData.id.in_(keep_ids)
        ).delete()
        
        db.session.commit()
        flash(f'Se eliminaron {deleted_count} lecturas antiguas. Se mantuvieron las 100 más recientes.', 'success')
    else:
        flash('No hay lecturas para limpiar', 'info')
    
    return redirect(url_for('user.dashboard'))

# ✅ Función para generar análisis de salud (YA LA TENÍAS)
def generate_health_analysis(data, user, alert_percentage, avg_bpm):
    """Genera mensajes y consejos personalizados según el estado de salud"""
    
    messages = []
    tips = []
    
    # Análisis general
    if alert_percentage < 10:
        messages.append("🎉 ¡Excelente! Tu ritmo cardíaco se mantiene muy estable.")
        tips.append("Continúa con tus buenos hábitos de salud.")
    elif alert_percentage < 30:
        messages.append("👍 Buen trabajo, tu ritmo cardíaco es mayormente estable.")
        tips.append("Mantén un estilo de vida saludable y monitorea regularmente.")
    else:
        messages.append("⚠️ Se han detectado varias anomalías. Es importante prestar atención.")
        tips.append("Considera consultar con un especialista para una evaluación completa.")
    
    # Análisis por condición cardíaca específica
    if user.heart_condition:
        if user.heart_condition == 'taquicardia':
            if avg_bpm > 100:
                messages.append("🔴 Se detectan valores consistentemente altos. Recomendamos:")
                tips.extend([
                    "Evita el consumo de cafeína y estimulantes",
                    "Practica técnicas de relajación y respiración",
                    "Mantén una hidratación adecuada"
                ])
            else:
                messages.append("💚 Buen control de la taquicardia")
                tips.append("Sigue las recomendaciones de tu cardiólogo")
                
        elif user.heart_condition == 'bradicardia':
            if avg_bpm < 50:
                messages.append("🔵 Se detectan valores consistentemente bajos. Recomendamos:")
                tips.extend([
                    "Realiza actividad física moderada regularmente",
                    "Mantén una alimentación balanceada",
                    "Consulta sobre posibles ajustes medicamentosos"
                ])
            else:
                messages.append("💚 Buen control de la bradicardia")
                tips.append("Continúa con tu seguimiento médico regular")
                
        elif user.heart_condition == 'arritmia':
            # Calcular variabilidad (simplificado)
            bpms = [d.bpm for d in data]
            variability = max(bpms) - min(bpms) if bpms else 0
            
            if variability > 50:
                messages.append("🔄 Alta variabilidad detectada. Recomendamos:")
                tips.extend([
                    "Evita situaciones de estrés intenso",
                    "Mantén un horario regular de sueño",
                    "Registra los episodios para compartir con tu médico"
                ])
            else:
                messages.append("💚 Buena estabilidad del ritmo cardíaco")
                tips.append("Sigue tomando tus medicamentos según indicación")
                
        elif user.heart_condition == 'hipertension':
            messages.append("🩺 Para tu condición de hipertensión:")
            tips.extend([
                "Controla tu consumo de sal",
                "Realiza ejercicio aeróbico regular",
                "Mide tu presión arterial regularmente"
            ])
    
    # Consejos generales basados en el promedio
    if avg_bpm > 90:
        tips.append("💡 Considera incorporar meditación o yoga para reducir el estrés")
    elif avg_bpm < 55:
        tips.append("💡 La actividad física moderada puede ayudar a aumentar tu ritmo cardíaco en reposo")
    
    return messages, tips

# ✅ NUEVA RUTA: Reporte Semanal (API para gráficas) (YA LA TENÍAS)
@user_bp.route('/api/weekly-report')
@login_required
def api_weekly_report():
    # Datos de los últimos 7 días
    week_ago = datetime.utcnow() - timedelta(days=7)
    daily_data = []
    
    for i in range(7):
        day_start = week_ago + timedelta(days=i)
        day_end = day_start + timedelta(days=1)
        
        day_readings = SensorData.query.filter(
            SensorData.user_id == current_user.id,
            SensorData.timestamp >= day_start,
            SensorData.timestamp < day_end
        ).all()
        
        day_bpms = [d.bpm for d in day_readings]
        avg_bpm = sum(day_bpms) / len(day_bpms) if day_bpms else 0
        alerts = len([d for d in day_readings if d.is_alert])
        
        daily_data.append({
            'date': day_start.strftime('%d/%m'),
            'avg_bpm': round(avg_bpm, 1),
            'alerts': alerts,
            'readings': len(day_readings)
        })
    
    return jsonify(daily_data)

# Agrega esta ruta después de las rutas existentes
# =============================================
# ENDPOINT PARA RECIBIR LECTURAS DE ARDUINO
# =============================================
# =============================================
# ENDPOINT PARA RECIBIR LECTURAS REALES DEL ARDUINO
# =============================================

@user_bp.route('/api/pulsos', methods=['POST'])
# @login_required  # Temporalmente sin login
def recibir_lectura_pulsos():
    try:
        data = request.get_json()
        print(f"📥 Datos recibidos de Arduino: {data}")
        
        # Validar datos requeridos
        if not data or 'pulsos' not in data or 'device_id' not in data:
            return jsonify({"status": "error", "message": "Datos incompletos"}), 400
        
        # Crear nueva lectura con datos REALES (user_id=1 temporal)
        sensor_data = SensorData(
            user_id=1,  # ← TEMPORAL: usar user_id=1 para pruebas
            bpm=data.get('pulsos'),
            is_alert=data.get('pulsos', 0) > 120  # ← TEMPORAL: alerta si > 120
        )
        
        # Guardar en base de datos
        db.session.add(sensor_data)
        db.session.commit()
        
        print(f"✅ Lectura REAL guardada: {data['pulsos']} bpm")
        return jsonify({
            "status": "success", 
            "message": "Lectura guardada",
            "id": sensor_data.id
        }), 200
        
    except Exception as e:
        print(f"❌ Error: {e}")
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500

# =============================================
# ENDPOINT ESPECIAL PARA ARDUINO SIN LOGIN
# =============================================

@user_bp.route('/api/arduino/pulsos', methods=['POST'])
def recibir_lectura_arduino():
    try:
        data = request.get_json()
        print(f"📥 Datos recibidos de Arduino: {data}")
        
        # Validar datos requeridos
        if not data or 'pulsos' not in data or 'device_id' not in data:
            return jsonify({"status": "error", "message": "Datos incompletos"}), 400
        
        # Crear nueva lectura con user_id=1 (temporal)
        sensor_data = SensorData(
            user_id=1,  # User temporal
            bpm=data.get('pulsos'),
            is_alert=data.get('pulsos', 0) > 120
        )
        
        # Guardar en base de datos
        db.session.add(sensor_data)
        db.session.commit()
        
        print(f"✅ Lectura Arduino guardada: {data['pulsos']} bpm")
        return jsonify({
            "status": "success", 
            "message": "Lectura guardada",
            "id": sensor_data.id
        }), 200
        
    except Exception as e:
        print(f"❌ Error: {e}")
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500