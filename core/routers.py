class LibreNMSRouter:
    """
    Route queries for LibreNMS models to librenms database
    """
    
    def db_for_read(self, model, **hints):
        if model._meta.db_table in ['devices', 'processors', 'mempools']:
            return 'librenms'
        return None
    
    def db_for_write(self, model, **hints):
        if model._meta.db_table in ['devices', 'processors', 'mempools']:
            return 'librenms'
        return None
    
    def allow_migrate(self, db, app_label, model_name=None, **hints):
        if db == 'librenms':
            return False
        return None
