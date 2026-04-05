from datetime import datetime
import pytz
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.contrib.auth import authenticate, login as auth_login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from .models import Device, Processor, Mempool, Port
import requests

# Email imports
from django.core.mail import send_mail
from django.conf import settings


def utc_to_ist(utc_time_str):
    """
    Convert LibreNMS UTC time string to IST
    Example input: '2026-01-28T10:00:25.000000Z'
    """
    if not utc_time_str:
        return "N/A"

    try:
        utc = pytz.utc
        ist = pytz.timezone("Asia/Kolkata")

        utc_dt = datetime.fromisoformat(
            utc_time_str.replace("Z", "+00:00")
        )
        ist_dt = utc_dt.astimezone(ist)

        return ist_dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return utc_time_str


def send_welcome_email(username, password, user_type, user_email):
    """
    Send welcome email to newly created user with credentials and login URL
    """
    try:
        subject = f'Welcome to Network Monitor System - Your {user_type.title()} Account'
        
        # Get the project URL from settings (you'll need to add this)
        project_url = getattr(settings, 'PROJECT_URL', 'http://your-domain.com')
        
        message = f"""
Hello {username},

Your account has been successfully created on the Network Monitor System!

Here are your login credentials:

Username: {username}
Password: {password}
Account Type: {user_type.title()}

You can access the system at:
{project_url}

Please keep this information secure and your password after your first login.

If you have any questions, please contact your system administrator.

Best regards,
Network Monitor Team
        """
        
        html_message = f"""
<html>
<body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
    <div style="max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #ddd; border-radius: 5px;">
        <h2 style="color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px;">
            Welcome to Network Monitor System
        </h2>
        
        <p>Hello <strong>{username}</strong>,</p>
        
        <p>Your account has been successfully created on the Network Monitor System!</p>
        
        <div style="background-color: #f8f9fa; padding: 15px; border-radius: 5px; margin: 20px 0;">
            <h3 style="color: #2c3e50; margin-top: 0;">Your Login Credentials:</h3>
            <table style="width: 100%;">
                <tr>
                    <td style="padding: 5px 0;"><strong>Username:</strong></td>
                    <td style="padding: 5px 0;">{username}</td>
                </tr>
                <tr>
                    <td style="padding: 5px 0;"><strong>Password:</strong></td>
                    <td style="padding: 5px 0;">{password}</td>
                </tr>
                <tr>
                    <td style="padding: 5px 0;"><strong>Account Type:</strong></td>
                    <td style="padding: 5px 0;"><span style="background-color: #3498db; color: white; padding: 2px 8px; border-radius: 3px;">{user_type.title()}</span></td>
                </tr>
            </table>
        </div>
        
        <div style="text-align: center; margin: 30px 0;">
            <a href="{project_url}" 
               style="background-color: #3498db; color: white; padding: 12px 30px; text-decoration: none; border-radius: 5px; display: inline-block;">
                Access System
            </a>
        </div>
        
        <div style="background-color: #fff3cd; border-left: 4px solid #ffc107; padding: 10px; margin: 20px 0;">
            <p style="margin: 0;"><strong>⚠️ Security Note:</strong> Please keep this information secure and your password after your first login.</p>
        </div>
        
        <p>If you have any questions, please contact your system administrator.</p>
        
        <hr style="border: none; border-top: 1px solid #ddd; margin: 20px 0;">
        
        <p style="color: #666; font-size: 12px; text-align: center;">
            Best regards,<br>
            Network Monitor Team
        </p>
    </div>
</body>
</html>
        """
        
        # Send email
        send_mail(
            subject=subject,
            message=message,  # Plain text version
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user_email],
            html_message=html_message,  # HTML version
            fail_silently=False,
        )
        
        return True
        
    except Exception as e:
        print(f"Error sending email: {str(e)}")
        return False


# ==================== AUTHENTICATION VIEWS ====================

def login_view(request):
    """Handle user login"""
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            auth_login(request, user)
            return redirect('home')
        else:
            return render(request, 'login.html', {'error': 'Invalid username or password'})
    
    return render(request, 'login.html')


def logout_view(request):
    """Handle user logout"""
    logout(request)
    return redirect('login')


# ==================== MAIN DASHBOARD VIEW ====================

@login_required
def home(request):
    """Home page with device list - fetch from API"""
    
    API_URL = "http://localhost/api/v0/devices"
    API_TOKEN = "c86bb535ec208264c153a6c45fd68fe0"
    
    headers = {"X-Auth-Token": API_TOKEN}
    
    # Fetch user list for User Management tab (only if admin)
    user_list = []
    if request.user.is_staff:
        users = User.objects.all().order_by('username')
        for u in users:
            user_list.append({
                'id': u.id,
                'username': u.username,
                'password_display': '••••••••',  # Hidden password
                'is_staff': u.is_staff
            })
    
    try:
        response = requests.get(API_URL, headers=headers)
        data = response.json()
        
        if data['status'] == 'ok':
            # Process devices
            devices_list = []
            for device in data['devices']:
                # Convert uptime to days and hours
                uptime_seconds = int(device.get('uptime', 0))
                uptime_days = uptime_seconds // 86400
                uptime_hours = (uptime_seconds % 86400) // 3600
                
                # Fetch CPU and Memory data from database
                device_id = device['device_id']
                processors = Processor.objects.using('librenms').filter(device_id=device_id)
                mempools = Mempool.objects.using('librenms').filter(device_id=device_id)
                
                # Calculate average CPU usage
                cpu_usage = 0
                if processors.exists():
                    cpu_usage = sum(p.processor_usage for p in processors) / len(processors)
                
                # Calculate average Memory usage
                memory_usage = 0
                if mempools.exists():
                    memory_usage = sum(m.mempool_perc for m in mempools) / len(mempools)
                
                # Check if both CPU and Memory are 0
                has_zero_metrics = (cpu_usage == 0 and memory_usage == 0)
                
                device_dict = {
                    'device_id': device['device_id'],
                    'hostname': device['hostname'],
                    'ip': device.get('ip', 'N/A'),
                    'os': device.get('os', 'Unknown'),
                    'status': bool(device.get('status', 0)),
                    'uptime_days': uptime_days,
                    'uptime_hours': uptime_hours,
                    'last_polled': utc_to_ist(device.get('last_polled')),
                    'last_polled_timetaken': round(float(device.get('last_polled_timetaken', 0)), 2),
                    'cpu_usage': round(cpu_usage, 2),
                    'memory_usage': round(memory_usage, 2),
                    'has_zero_metrics': has_zero_metrics
                }
                
                devices_list.append(device_dict)
            
            # Sort devices by device_id in ascending order
            devices_list.sort(key=lambda x: x['device_id'])
            
            return render(request, 'home.html', {
                'devices': devices_list,
                'user_list': user_list
            })
        else:
            return render(request, 'home.html', {
                'error': 'API Error',
                'devices': [],
                'user_list': user_list
            })
    
    except Exception as e:
        # Fallback to database if API fails
        try:
            devices = Device.objects.using('librenms').all().order_by('device_id')
            # Add CPU and Memory data for fallback
            devices_with_metrics = []
            for device in devices:
                processors = Processor.objects.using('librenms').filter(device_id=device.device_id)
                mempools = Mempool.objects.using('librenms').filter(device_id=device.device_id)
                
                cpu_usage = 0
                if processors.exists():
                    cpu_usage = sum(p.processor_usage for p in processors) / len(processors)
                
                memory_usage = 0
                if mempools.exists():
                    memory_usage = sum(m.mempool_perc for m in mempools) / len(mempools)
                
                device.cpu_usage = round(cpu_usage, 2)
                device.memory_usage = round(memory_usage, 2)
                device.has_zero_metrics = (cpu_usage == 0 and memory_usage == 0)
                devices_with_metrics.append(device)
            
            return render(request, 'home.html', {
                'devices': devices_with_metrics,
                'api_error': str(e),
                'user_list': user_list
            })
        except:
            return render(request, 'home.html', {
                'error': f'Error: {str(e)}',
                'devices': [],
                'user_list': user_list
            })


# ==================== USER MANAGEMENT VIEWS ====================

@login_required
def create_user(request):
    """Create new user - admin only"""
    if not request.user.is_staff:
        messages.error(request, 'You do not have permission to create users')
        return redirect('home')
    
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user_type = request.POST.get('user_type')
        user_email = request.POST.get('email')  # Get email from form
        
        try:
            # Check if user already exists
            if User.objects.filter(username=username).exists():
                messages.error(request, f'User "{username}" already exists')
                return redirect('home')
            
            # Validate email
            if not user_email or '@' not in user_email:
                messages.error(request, 'Please provide a valid email address')
                return redirect('home')
            
            # Create new user
            user = User.objects.create_user(username=username, password=password, email=user_email)
            
            # Set user type (admin or regular user)
            if user_type == 'admin':
                user.is_staff = True
                user.is_superuser = True
            else:
                user.is_staff = False
                user.is_superuser = False
            
            user.save()
            
            # Send welcome email
            email_sent = send_welcome_email(username, password, user_type, user_email)
            
            if email_sent:
                messages.success(request, f'User "{username}" created successfully as {user_type}. Welcome email sent to {user_email}')
            else:
                messages.warning(request, f'User "{username}" created successfully as {user_type}, but email could not be sent.')
            
            return redirect('home')
            
        except Exception as e:
            messages.error(request, f'Error creating user: {str(e)}')
            return redirect('home')
    
    return redirect('home')


@login_required
def edit_user(request):
    """Edit user - admin only"""
    if not request.user.is_staff:
        messages.error(request, 'You do not have permission to edit users')
        return redirect('home')
    
    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        password = request.POST.get('password')
        user_type = request.POST.get('user_type')
        
        try:
            user = User.objects.get(id=user_id)
            
            # Update password only if provided
            if password and password.strip():
                user.set_password(password)
            
            # Update user type
            if user_type == 'admin':
                user.is_staff = True
                user.is_superuser = True
            else:
                user.is_staff = False
                user.is_superuser = False
            
            user.save()
            
            messages.success(request, f'User "{user.username}" updated successfully')
            return redirect('home')
            
        except User.DoesNotExist:
            messages.error(request, 'User not found')
            return redirect('home')
        except Exception as e:
            messages.error(request, f'Error updating user: {str(e)}')
            return redirect('home')
    
    return redirect('home')


@login_required
def delete_user(request):
    """Delete user - admin only"""
    if not request.user.is_staff:
        messages.error(request, 'You do not have permission to delete users')
        return redirect('home')
    
    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        
        try:
            user = User.objects.get(id=user_id)
            
            # Prevent deleting yourself
            if user.id == request.user.id:
                messages.error(request, 'You cannot delete your own account')
                return redirect('home')
            
            username = user.username
            user.delete()
            
            messages.success(request, f'User "{username}" deleted successfully')
            return redirect('home')
            
        except User.DoesNotExist:
            messages.error(request, 'User not found')
            return redirect('home')
        except Exception as e:
            messages.error(request, f'Error deleting user: {str(e)}')
            return redirect('home')
    
    return redirect('home')


# ==================== DEVICE VIEWS (UNCHANGED) ====================

@login_required
def device_metrics(request, device_id):
    """Display CPU, Memory and Port metrics for a device"""
    try:
        device = Device.objects.using('librenms').get(device_id=device_id)
        processors = Processor.objects.using('librenms').filter(device_id=device_id)
        mempools = Mempool.objects.using('librenms').filter(device_id=device_id)
        
        # Fetch ports from DATABASE instead of API
        ports = Port.objects.using('librenms').filter(
            device_id=device_id,
            deleted=False,  # Exclude deleted ports
            disabled=0,     # Exclude disabled ports
            ignore=0        # Exclude ignored ports
        ).order_by('ifIndex')
        
        # Categorize ports based on ifAdminStatus
        occupied_ports = []
        unoccupied_ports = []
        
        for port in ports:
            port_data = {
                'port_id': port.port_id,
                'ifName': port.ifName or port.ifDescr or 'N/A',
                'ifAdminStatus': port.ifAdminStatus,
                'ifOperStatus': port.ifOperStatus,
            }
            
            # Occupied if ifAdminStatus is 'up', otherwise Unoccupied
            if port.ifAdminStatus == 'up':
                port_data['usage'] = 'Occupied'
                occupied_ports.append(port_data)
            else:
                port_data['usage'] = 'Unoccupied'
                unoccupied_ports.append(port_data)
        
        # Calculate statistics
        total_ports = len(occupied_ports) + len(unoccupied_ports)
        occupied_count = len(occupied_ports)
        unoccupied_count = len(unoccupied_ports)
        
        # Count operational status for occupied ports
        occupied_up = sum(1 for p in occupied_ports if p['ifOperStatus'] == 'up')
        occupied_down = sum(1 for p in occupied_ports if p['ifOperStatus'] == 'down')
        
        # Count operational status for unoccupied ports
        unoccupied_up = sum(1 for p in unoccupied_ports if p['ifOperStatus'] == 'up')
        unoccupied_down = sum(1 for p in unoccupied_ports if p['ifOperStatus'] == 'down')
        
        port_stats = {
            'total': total_ports,
            'occupied': occupied_count,
            'unoccupied': unoccupied_count,
            'occupied_up': occupied_up,
            'occupied_down': occupied_down,
            'unoccupied_up': unoccupied_up,
            'unoccupied_down': unoccupied_down,
        }
        
        context = {
            'device': device,
            'processors': processors,
            'mempools': mempools,
            'occupied_ports': occupied_ports,
            'unoccupied_ports': unoccupied_ports,
            'port_stats': port_stats,
        }
        return render(request, 'device_metrics.html', context)
    except Device.DoesNotExist:
        return render(request, 'home.html', {'error': 'Device not found'})


@login_required
def api_device_metrics(request, device_id):
    """API endpoint - return JSON"""
    try:
        device = Device.objects.using('librenms').get(device_id=device_id)
        processors = Processor.objects.using('librenms').filter(device_id=device_id)
        mempools = Mempool.objects.using('librenms').filter(device_id=device_id)
        
        data = {
            'device_id': device_id,
            'hostname': device.hostname,
            'ip': device.ip,
            'status': device.status,
            'cpu': [
                {
                    'description': p.processor_descr,
                    'usage': p.processor_usage,
                    'type': p.processor_type
                } for p in processors
            ],
            'memory': [
                {
                    'description': m.mempool_descr,
                    'usage_percent': m.mempool_perc,
                    'used': m.mempool_used,
                    'free': m.mempool_free
                } for m in mempools
            ]
        }
        return JsonResponse(data)
    except Device.DoesNotExist:
        return JsonResponse({'error': 'Device not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
def devices_from_api(request):
    """Fetch devices from LibreNMS API instead of database"""
    
    API_URL = "http://localhost/api/v0/devices"
    API_TOKEN = "c86bb535ec208264c153a6c45fd68fe0"
    
    headers = {"X-Auth-Token": API_TOKEN}
    
    try:
        response = requests.get(API_URL, headers=headers)
        data = response.json()
        
        if data['status'] == 'ok':
            # Process devices
            devices_list = []
            for device in data['devices']:
                # Convert uptime to days and hours
                uptime_seconds = device.get('uptime', 0)
                uptime_days = uptime_seconds // 86400
                uptime_hours = (uptime_seconds % 86400) // 3600
                
                devices_list.append({
                    'device_id': device['device_id'],
                    'hostname': device['hostname'],
                    'ip': device['ip'],
                    'os': device['os'],
                    'status': device['status'],
                    'uptime_days': uptime_days,
                    'uptime_hours': uptime_hours,
                    'last_polled': device['last_polled'],
                    'last_polled_timetaken': round(device['last_polled_timetaken'], 2)
                })
            
            return render(request, 'devices_api.html', {'devices': devices_list})
        else:
            return render(request, 'devices_api.html', {'error': 'API Error'})
    
    except Exception as e:
        return render(request, 'devices_api.html', {'error': str(e)})
