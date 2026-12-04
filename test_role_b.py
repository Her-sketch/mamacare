import re
from app import app, init_db

app.config['TESTING'] = True
init_db()
c = app.test_client()

# login as patient
r = c.post('/login', data={'username': 'demo_patient', 'password': 'password123'}, follow_redirects=True)
print('login patient:', r.status_code)

# get patient dashboard to find an appointment id
r = c.get('/patient')
ids = re.findall(rb'/appointment/(\d+)/cancel', r.data)
print('patient appointment ids found:', ids)

# cancel first appointment
if ids:
    aid = ids[0].decode()
    r = c.post(f'/appointment/{aid}/cancel', follow_redirects=True)
    print('cancel status:', r.status_code, '| cancelled flash:', b'cancelled' in r.data.lower())

# reschedule another
if len(ids) > 1:
    aid = ids[1].decode()
    r = c.post(f'/appointment/{aid}/reschedule', follow_redirects=True)
    print('reschedule status:', r.status_code, '| reschedule flash:', b'reschedule' in r.data.lower())

# logout, login as provider, check filter
c.post('/logout')
r = c.post('/login', data={'username': 'demo_provider', 'password': 'password123'}, follow_redirects=True)
print('login provider:', r.status_code)
r = c.get('/provider?status=Confirmed')
print('provider filter status=Confirmed:', r.status_code, '| rendered rows contain Confirmed:', b'>Confirmed<' in r.data)
r = c.get('/provider?facility=Meru')
print('provider facility filter Meru:', r.status_code, '| rows with Meru:', r.data.count(b'Meru Demo Maternal Clinic'))
r = c.get('/provider?date_from=2026-12-10')
print('provider date_from filter:', r.status_code)
