from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from shared.models import db, User, Device, SensorData
from shared.forms import CreateAdminForm
from datetime import datetime, timedelta

admin_bp = Blueprint('admin', __name__)

@admin_bp.before_request
def restrict_to_admin():
    if not current_user.is_authenticated or current_user.role != 'admin':
        flash('Acceso denegado. Se requiere rol de administrador.', 'danger')
        return redirect(url_for('admin_login'))

# ✅ RUTA DASHBOARD CORREGIDA
@admin_bp.route('/dashboard')
@login_required
def admin_dashboard():
    # Estadísticas según el tipo de admin - CORREGIDAS
    if current_user.is_root_admin():
        # Root admin ve todo
        total_users = User.query.filter_by(role='user', is_active=True).count()
        recent_users = User.query.filter_by(role='user').order_by(User.created_at.desc()).limit(5).all()
        total_admins = User.query.filter_by(role='admin').count() - 1  # Excluirse a sí mismo
        
    else:
        # Admin normal - CORREGIDO: contar TODOS los usuarios
        total_users = User.query.filter_by(role='user', is_active=True).count()
        recent_users = User.query.filter_by(role='user').order_by(User.created_at.desc()).limit(5).all()
        total_admins = 0
    
    stats = {
        'total_users': total_users,
        'total_devices': Device.query.count(),
        'used_devices': Device.query.filter_by(is_used=True).count(),
        'available_devices': Device.query.filter_by(is_used=False).count(),
        'total_alerts': SensorData.query.filter_by(is_alert=True).count(),
        'total_admins': total_admins,
        'my_users': User.query.filter_by(created_by=current_user.id).count(),
        'is_root_admin': current_user.is_root_admin()
    }
    
    return render_template('admin/dashboard.html', stats=stats, recent_users=recent_users)

# ✅ RUTA USUARIOS CORREGIDA para admin normal
@admin_bp.route('/users')
@login_required
def admin_users():
    if current_user.is_root_admin():
        # Root admin ve todos los usuarios
        users_list = User.query.filter_by(role='user').order_by(User.created_at.desc()).all()
    else:
        # Admin normal - CORREGIDO: mostrar TODOS los usuarios
        users_list = User.query.filter_by(role='user').order_by(User.created_at.desc()).all()
    
    return render_template('admin/users.html', users=users_list)

# ✅ RUTA ELIMINAR USUARIO
@admin_bp.route('/user/delete/<int:user_id>', methods=['POST'])
@login_required
def admin_delete_user(user_id):
    user = User.query.get_or_404(user_id)
    
    if not current_user.can_delete_user(user):
        flash('No tienes permisos para eliminar este usuario', 'danger')
        return redirect(url_for('admin.admin_users'))
    
    if user.device_code:
        device = Device.query.filter_by(device_code=user.device_code).first()
        if device:
            device.is_used = False
    
    SensorData.query.filter_by(user_id=user_id).delete()
    
    db.session.delete(user)
    db.session.commit()
    
    flash('Usuario eliminado correctamente', 'success')
    return redirect(url_for('admin.admin_users'))

# ✅ RUTA DISPOSITIVOS
@admin_bp.route('/devices')
@login_required
def admin_devices():
    devices_list = Device.query.order_by(Device.created_at).all()
    return render_template('admin/devices.html', devices=devices_list)

# ✅ RUTA CREAR ADMIN
@admin_bp.route('/create-admin', methods=['GET', 'POST'])
@login_required
def admin_create_admin():
    if not current_user.is_root_admin():
        flash('Solo el administrador principal puede crear nuevos administradores', 'danger')
        return redirect(url_for('admin.admin_dashboard'))
    
    form = CreateAdminForm()
    
    if form.validate_on_submit():
        if User.query.filter_by(username=form.username.data).first():
            flash('El nombre de usuario ya existe', 'danger')
            return render_template('admin/create_admin.html', form=form)
        
        if User.query.filter_by(email=form.email.data).first():
            flash('El email ya está registrado', 'danger')
            return render_template('admin/create_admin.html', form=form)
        
        admin = User(
            username=form.username.data,
            email=form.email.data,
            role='admin',
            created_by=current_user.id
        )
        admin.set_password(form.password.data)
        
        db.session.add(admin)
        db.session.commit()
        
        flash('Administrador creado exitosamente', 'success')
        return redirect(url_for('admin.admin_dashboard'))
    
    return render_template('admin/create_admin.html', form=form)

# ✅ RUTA: Gestión de Administradores
@admin_bp.route('/admins')
@login_required
def admin_admins():
    if not current_user.is_root_admin():
        flash('Solo el administrador principal puede gestionar otros administradores', 'danger')
        return redirect(url_for('admin.admin_dashboard'))
    
    admins_list = User.query.filter(
        User.role == 'admin',
        User.id != current_user.id
    ).order_by(User.created_at.desc()).all()
    
    return render_template('admin/admins.html', admins=admins_list)

# ✅ RUTA: Eliminar Administrador
@admin_bp.route('/admin/delete/<int:admin_id>', methods=['POST'])
@login_required
def admin_delete_admin(admin_id):
    if not current_user.is_root_admin():
        flash('Solo el administrador principal puede eliminar otros administradores', 'danger')
        return redirect(url_for('admin.admin_dashboard'))
    
    target_admin = User.query.get_or_404(admin_id)
    
    if target_admin.is_root_admin():
        flash('No se puede eliminar al administrador principal', 'danger')
        return redirect(url_for('admin.admin_admins'))
    
    if target_admin.role != 'admin':
        flash('El usuario no es un administrador', 'danger')
        return redirect(url_for('admin.admin_admins'))
    
    users_created = User.query.filter_by(created_by=target_admin.id).all()
    for user in users_created:
        SensorData.query.filter_by(user_id=user.id).delete()
    
    User.query.filter_by(created_by=target_admin.id).delete()
    
    db.session.delete(target_admin)
    db.session.commit()
    
    flash('Administrador eliminado correctamente', 'success')
    return redirect(url_for('admin.admin_admins'))

# ✅ RUTA API STATS
@admin_bp.route('/api/stats')
@login_required
def admin_api_stats():
    stats = {
        'total_users': User.query.filter_by(role='user', is_active=True).count(),
        'used_devices': Device.query.filter_by(is_used=True).count(),
        'available_devices': Device.query.filter_by(is_used=False).count(),
        'active_alerts': SensorData.query.filter_by(is_alert=True).count()
    }
    return jsonify(stats)

# ✅ RUTA: Reportes de Usuarios para Admin (CORREGIDA)
@admin_bp.route('/user-reports')
@login_required
def admin_user_reports():
    if current_user.is_root_admin():
        # Root admin ve todos los usuarios
        users = User.query.filter_by(role='user', is_active=True).all()
    else:
        # Admin normal - CORREGIDO: mostrar TODOS los usuarios
        users = User.query.filter_by(role='user', is_active=True).all()
    
    user_reports = []
    for user in users:
        week_ago = datetime.utcnow() - timedelta(days=7)
        user_data = SensorData.query.filter(
            SensorData.user_id == user.id,
            SensorData.timestamp >= week_ago
        ).all()
        
        total_readings = len(user_data)
        alert_readings = len([d for d in user_data if d.is_alert])
        avg_bpm = sum([d.bpm for d in user_data]) / total_readings if total_readings > 0 else 0
        
        if total_readings == 0:
            status = "Sin datos"
            status_class = "secondary"
        elif alert_readings / total_readings < 0.1:
            status = "Excelente"
            status_class = "success"
        elif alert_readings / total_readings < 0.3:
            status = "Estable"
            status_class = "warning"
        else:
            status = "Necesita atención"
            status_class = "danger"
        
        user_reports.append({
            'user': user,
            'total_readings': total_readings,
            'alert_readings': alert_readings,
            'avg_bpm': round(avg_bpm, 1),
            'status': status,
            'status_class': status_class,
            'last_reading': user_data[0].timestamp if user_data else None
        })
    
    return render_template('admin/user_reports.html', user_reports=user_reports)

# ✅ RUTA: Reporte Detallado de un Usuario (CORREGIDA)
@admin_bp.route('/user-report/<int:user_id>')
@login_required
def admin_user_detailed_report(user_id):
    user = User.query.get_or_404(user_id)
    
    if user.role == 'admin':
        flash('No se puede ver reporte de administrador', 'danger')
        return redirect(url_for('admin.admin_user_reports'))
    
    # ✅ CORREGIDO: Admin normal PUEDE ver detalles de todos los usuarios
    if not current_user.is_root_admin():
        # Admin normal puede ver detalles de cualquier usuario
        # (solo se restringe eliminar, no ver)
        pass  # Permitir acceso
    
    month_ago = datetime.utcnow() - timedelta(days=30)
    user_data = SensorData.query.filter(
        SensorData.user_id == user.id,
        SensorData.timestamp >= month_ago
    ).order_by(SensorData.timestamp.desc()).all()
    
    total_readings = len(user_data)
    alert_readings = len([d for d in user_data if d.is_alert])
    avg_bpm = sum([d.bpm for d in user_data]) / total_readings if total_readings > 0 else 0
    
    weekly_data = []
    for i in range(4):
        week_start = datetime.utcnow() - timedelta(weeks=(4-i))
        week_end = week_start + timedelta(weeks=1)
        
        week_readings = SensorData.query.filter(
            SensorData.user_id == user.id,
            SensorData.timestamp >= week_start,
            SensorData.timestamp < week_end
        ).all()
        
        week_bpms = [d.bpm for d in week_readings]
        week_avg_bpm = sum(week_bpms) / len(week_bpms) if week_bpms else 0
        week_alerts = len([d for d in week_readings if d.is_alert])
        
        weekly_data.append({
            'week': f"Sem {i+1}",
            'avg_bpm': round(week_avg_bpm, 1),
            'alerts': week_alerts,
            'readings': len(week_readings)
        })
    
    return render_template('admin/user_detailed_report.html',
                         user=user,
                         user_data=user_data,
                         total_readings=total_readings,
                         alert_readings=alert_readings,
                         avg_bpm=avg_bpm,
                         weekly_data=weekly_data,
                         month_ago=month_ago)