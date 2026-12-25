"""Offline tests of the notification transport with synthetic messages."""
import json
import smtplib
import ssl

import pytest

from scripts import smtp_delivery as email


def smtp_settings(**changes):
    value = {'provider': 'smtp', 'tls': 'ssl', 'port': 465, 'host': 'smtp.example.test',
             'username': 'synthetic-user', 'password': 'synthetic-password',
             'from': 'radar@example.test', 'to': 'reader@example.test'}
    return json.dumps(value | changes)


class SMTP:
    def __init__(self, *, failure=None, data_code=250, rcpt_code=250, quit_failure=False):
        self.failure, self.data_code, self.rcpt_code, self.quit_failure = failure, data_code, rcpt_code, quit_failure
        self.calls, self.raw = [], None
    def ehlo(self):
        self.calls.append('ehlo')
        return 250, b'ok'
    def starttls(self, context):
        assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
        self.calls.append('starttls')
    def login(self, username, password):
        self.calls.append('login')
        if self.failure == 'auth':
            raise smtplib.SMTPAuthenticationError(535, b'private auth text')
    def mail(self, address):
        self.calls.append('mail')
        return 250, b'ok'
    def rcpt(self, address):
        self.calls.append('rcpt')
        return self.rcpt_code, b'private address response'
    def data(self, content):
        self.calls.append('data')
        self.raw = content
        if self.failure == 'disconnect':
            raise smtplib.SMTPServerDisconnected('private connection detail')
        if self.failure == 'data_reject':
            raise smtplib.SMTPDataError(self.data_code, b'private rejection text')
        return self.data_code, b'private provider response'
    def quit(self):
        self.calls.append('quit')
        if self.quit_failure:
            raise smtplib.SMTPServerDisconnected('lost QUIT')
    def close(self):
        self.calls.append('close')


class SMTPModule:
    def __init__(self, client=None, connect_error=None):
        self.client = client or SMTP()
        self.connect_error = connect_error
        self.calls = 0
    def SMTP_SSL(self, host, port, timeout, context):
        assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
        return self.SMTP(host, port, timeout)
    def SMTP(self, host, port, timeout):
        self.calls += 1
        assert timeout == 20
        if self.connect_error:
            raise self.connect_error
        return self.client


PAYLOAD = {'subject': '[測試通知]', 'body': '測試回報，非新增事件裁決。\n', 'payload_hash': 'a' * 64}


@pytest.mark.parametrize(('tls', 'port'), [('ssl', 465), ('starttls', 587)])
def test_smtp_tls_acceptance_is_sanitized_and_not_inbox_proof(tls, port):
    module = SMTPModule()
    result = email.send(PAYLOAD, smtp_settings(tls=tls, port=port), smtp_module=module)
    assert result['status'] == 'provider_accepted' and result['smtp_code'] == 250
    if tls == 'starttls':
        assert module.client.calls[:4] == ['ehlo', 'starttls', 'ehlo', 'login']
    assert 'delivered' not in result
    assert 'private' not in json.dumps(result) and 'example.test' not in json.dumps(result)
    assert b'Message-ID:' in module.client.raw


@pytest.mark.parametrize(('client', 'expected', 'retry'), [
    (SMTP(failure='auth'), 'definite_nonacceptance', False),
    (SMTP(rcpt_code=550), 'definite_nonacceptance', False),
    (SMTP(rcpt_code=450), 'definite_nonacceptance', True),
    (SMTP(data_code=451), 'definite_nonacceptance', True),
    (SMTP(failure='data_reject', data_code=554), 'definite_nonacceptance', False),
    (SMTP(failure='disconnect'), 'delivery_unknown', False),
    (SMTP(data_code=354), 'delivery_unknown', False),
    (SMTP(quit_failure=True), 'provider_accepted', False),
])
def test_smtp_protocol_failures_are_classified_before_retry(client, expected, retry):
    result = email.send(PAYLOAD, smtp_settings(), smtp_module=SMTPModule(client))
    assert result['status'] == expected and result['retryable'] is retry
    assert 'private' not in json.dumps(result)
    if client.rcpt_code != 250:
        assert 'data' not in client.calls


@pytest.mark.parametrize('error', [OSError('private network'), ssl.SSLCertVerificationError('private cert')])
def test_pre_data_connection_failure_is_definite_nonacceptance(error):
    result = email.send(PAYLOAD, smtp_settings(), smtp_module=SMTPModule(connect_error=error))
    assert result['status'] == 'definite_nonacceptance'
    assert result['retryable'] is not isinstance(error, ssl.SSLCertVerificationError)


@pytest.mark.parametrize('change', [
    {'tls': 'none'}, {'port': 25}, {'host': 'https://smtp.example.test'},
    {'to': 'one@example.test,two@example.test'}, {'from': 'x@example.test\r\nBcc: evil@example.test'},
    {'password': ''}, {'provider': 'other'},
])
def test_invalid_settings_never_connect_or_expose_configuration(change):
    module = SMTPModule()
    result = email.send(PAYLOAD, smtp_settings(**change), smtp_module=module)
    assert result['status'] == 'definite_nonacceptance' and result['retryable'] is False
    assert module.calls == 0 and result['error_type'] == 'EmailSettingsInvalid'


def test_missing_settings_records_failure_not_success():
    result = email.send(PAYLOAD, '', smtp_module=SMTPModule())
    assert result['status'] == 'definite_nonacceptance' and result['phase'] == 'config'
