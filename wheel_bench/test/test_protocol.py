from wheel_bench import protocol


def test_format_commands():
    assert protocol.fmt_speed(0, 80.4) == 'V 0 80\n'
    assert protocol.fmt_speed(0, -120) == 'V 0 -120\n'
    assert protocol.fmt_stop() == 'STOP\n'
    assert protocol.fmt_heartbeat() == 'HB\n'


def test_clamp():
    assert protocol.clamp(250, 170) == 170
    assert protocol.clamp(-250, 170) == -170
    assert protocol.clamp(50, 170) == 50


def test_parse_state():
    assert protocol.parse_state('S 0 52.3 OK') == (0, 52.3, 'OK')
    assert protocol.parse_state('S 0 abc OK') is None
    assert protocol.parse_state('garbage') is None


def test_parse_command():
    assert protocol.parse_command('V 0 80') == ('V', 0, 80.0)
    assert protocol.parse_command('STOP') == ('STOP',)
    assert protocol.parse_command('HB') == ('HB',)
    assert protocol.parse_command('V 0') is None
