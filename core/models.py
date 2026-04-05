from django.db import models
from django.utils import timezone
from datetime import timedelta
# from utils.telegram_alerts import send_telegram_alert, format_device_alert
from django.conf import settings



class Device(models.Model):
    device_id = models.AutoField(primary_key=True)
    hostname = models.CharField(max_length=255)
    sysName = models.CharField(max_length=255, blank=True, null=True)
    ip = models.CharField(max_length=45, blank=True, null=True)
    status = models.BooleanField(default=True)
    uptime = models.BigIntegerField(blank=True, null=True)
    os = models.CharField(max_length=32, blank=True, null=True)
    sysDescr = models.TextField(blank=True, null=True)
    last_polled = models.DateTimeField(blank=True, null=True)
    last_polled_timetaken = models.FloatField(blank=True, null=True)
    



    class Meta:
        managed = False
        db_table = 'devices'
        
    def __str__(self):
        return self.hostname
    
    def data_age_minutes(self):
        """Return how many minutes ago device was polled"""
        if self.last_polled:
            now = timezone.now()
            delta = now - self.last_polled
            return int(delta.total_seconds() / 60)
        return None
    
    def is_data_fresh(self):
        """Check if data is fresh (polled in last 10 minutes)"""
        age = self.data_age_minutes()
        return age is not None and age < 10


class Processor(models.Model):
    processor_id = models.AutoField(primary_key=True)
    device_id = models.IntegerField()
    processor_descr = models.CharField(max_length=64)
    processor_usage = models.IntegerField()
    processor_type = models.CharField(max_length=32)
    
    class Meta:
        managed = False
        db_table = 'processors'
        
    def __str__(self):
        return f"{self.processor_descr} - {self.processor_usage}%"


class Mempool(models.Model):
    mempool_id = models.AutoField(primary_key=True)
    device_id = models.IntegerField()
    mempool_descr = models.CharField(max_length=64)
    mempool_perc = models.IntegerField()
    mempool_used = models.BigIntegerField()
    mempool_free = models.BigIntegerField()
    
    class Meta:
        managed = False
        db_table = 'mempools'
        
    def __str__(self):
        return f"{self.mempool_descr} - {self.mempool_perc}%"


class Port(models.Model):
    port_id = models.AutoField(primary_key=True)
    device_id = models.IntegerField()
    ifDescr = models.CharField(max_length=255, blank=True, null=True)
    ifName = models.CharField(max_length=255, blank=True, null=True)
    portName = models.CharField(max_length=128, blank=True, null=True)
    ifIndex = models.BigIntegerField(blank=True, null=True)
    ifSpeed = models.BigIntegerField(blank=True, null=True)
    ifOperStatus = models.CharField(max_length=16, blank=True, null=True)
    ifAdminStatus = models.CharField(max_length=16, blank=True, null=True)
    ifType = models.CharField(max_length=64, blank=True, null=True)
    ifAlias = models.CharField(max_length=255, blank=True, null=True)
    ifPhysAddress = models.CharField(max_length=64, blank=True, null=True)
    disabled = models.BooleanField(default=False)
    deleted = models.BooleanField(default=False)
    ignore = models.BooleanField(default=False)
    
    class Meta:
        managed = False
        db_table = 'ports'
        
    def __str__(self):
        return f"{self.ifName or self.ifDescr} - {self.ifOperStatus}"
