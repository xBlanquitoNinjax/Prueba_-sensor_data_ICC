from app import app, db
from shared.models import Device

with app.app_context():
    print("=== ELIMINANDO DISPOSITIVOS ANTIGUOS ===")
    
    # Contar antes
    before_count = Device.query.count()
    print(f"Dispositivos antes: {before_count}")
    
    # Eliminar todos los dispositivos que empiezan con "DEVICE_"
    old_devices = Device.query.filter(Device.device_code.like('DEVICE_%')).all()
    print(f"Dispositivos antiguos encontrados: {len(old_devices)}")
    
    for device in old_devices:
        print(f"🗑️  Eliminando: {device.device_code}")
        db.session.delete(device)
    
    db.session.commit()
    
    # Contar después
    after_count = Device.query.count()
    new_devices = Device.query.filter(Device.device_code.like('HR-SENSOR-%')).count()
    
    print(f"\\\\n📊 RESULTADO:")
    print(f"  Dispositivos eliminados: {before_count - after_count}")
    print(f"  Dispositivos totales ahora: {after_count}")
    print(f"  Dispositivos nuevos (HR-SENSOR-): {new_devices}")
    
    if after_count == 20 and new_devices == 20:
        print("✅ ✅ ¡PERFECTO! Solo 20 dispositivos nuevos")
    else:
        print("⚠️  Aún hay problema con la cantidad de dispositivos")
