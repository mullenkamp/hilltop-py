"""
Offline tests: every request is answered by a fake transport, so these run without a network.

The XML below has the shape of real responses from a Hilltop server (Gisborne District Council,
recorded 2026-11-28). The macron cases are synthetic; GDC's own non-ASCII text arrives as XML
character references (its temperature units are `&#176;C`), which 2.4.0 also stripped.
"""
import urllib.parse
import xml.etree.ElementTree as ET

import pandas as pd
import pytest

from hilltoppy import mountain_top, web_service
from hilltoppy.mountain_top import Hilltop
from hilltoppy.utils import convert_value

BASE = 'http://example.test/'
HTS = 'data.hts'

SITE_LIST = """<?xml version="1.0" ?>
<HilltopServer>
<Agency>Test Agency</Agency>
<Site Name="Waipaoa River at Ōtāne">
<Latitude>-38.4</Latitude>
<Longitude>177.9</Longitude>
<SiteID>01234</SiteID>
<FirstSynonym></FirstSynonym>
<Altitude>7m</Altitude>
<Comment>Datum 5 m³/s note, −5 m below gauge zero</Comment>
<Flag>False</Flag>
</Site>
</HilltopServer>
"""

SITE_INFO = """<?xml version="1.0" ?>
<HilltopServer>
<Agency>Test Agency</Agency>
<Site Name="Waipaoa River at Ōtāne">
<SiteID>01234</SiteID>
<Altitude>7m</Altitude>
<Comment>Whakatāne gauge – moved 2019</Comment>
<Inactive>False</Inactive>
</Site>
</HilltopServer>
"""

MEASUREMENT_LIST = """<?xml version="1.0" ?>
<HilltopServer>
<Agency>Test Agency</Agency>
<DataSource Name="Water Level" Site="Waipaoa River at Ōtāne" >
<NumItems>1</NumItems>
<TSType>StdSeries</TSType>
<DataType>SimpleTimeSeries</DataType>
<Interpolation>Instant</Interpolation>
<From>2000-01-01T00:00:00</From>
<To>2026-11-28T15:30:00</To>
<Measurement Name="Flow">
<Units>m³/s</Units>
<Format>###.###</Format>
<RequestAs>Flow</RequestAs>
<Item>2</Item>
</Measurement>
</DataSource>
</HilltopServer>
"""

GET_DATA = """<?xml version="1.0" ?>
<Hilltop>
<Agency>Test Agency</Agency>
<Measurement SiteName="Waipaoa River at Ōtāne">
<DataSource Name="Water Level" NumItems="2">
<TSType>StdSeries</TSType>
<DataType>SimpleTimeSeries</DataType>
<Interpolation>Instant</Interpolation>
<ItemInfo ItemNumber="2">
<ItemName>Flow</ItemName><ItemFormat>F</ItemFormat><Units>m³/s</Units><Format>###.###</Format>
</ItemInfo>
</DataSource>
<Data DateFormat="Calendar" NumItems="2">
<E><T>2026-11-20T00:00:00</T><I1>2.2</I1><I2>10.5</I2></E>
<E><T>2026-11-20T00:05:00</T><I1>2.3</I1><I2>10.75</I2></E>
</Data>
</Measurement>
</Hilltop>
"""

ERROR_NO_DATA = '<HilltopServer><Error>No data from  1-Jan-2030 00:00:00 to  2-Jan-2030 00:00:00</Error></HilltopServer>'


class FakeServer:
    """Answers each request from a dict keyed by the Request parameter, and records the requests."""

    def __init__(self, responses):
        self.responses = responses
        self.requests = []

    def __call__(self, url, timeout=60, **kwargs):  # noqa: ARG002 - the real signature
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        request = query['Request'][0]
        self.requests.append((request, query))
        return ET.fromstring(self.responses[request].encode('utf-8'))


@pytest.fixture
def server(monkeypatch):
    fake = FakeServer({'SiteList': SITE_LIST, 'SiteInfo': SITE_INFO, 'MeasurementList': MEASUREMENT_LIST,
                       'GetData': GET_DATA})
    # both modules import get_hilltop_xml by name, so patching hilltoppy.utils alone has no effect
    monkeypatch.setattr(web_service, 'get_hilltop_xml', fake)
    monkeypatch.setattr(mountain_top, 'get_hilltop_xml', fake)
    return fake


# --- convert_value ---------------------------------------------------------------------------

def test_convert_value_keeps_non_ascii_text():
    assert convert_value('Waipaoa River at Ōtāne') == 'Waipaoa River at Ōtāne'
    assert convert_value('m³/s') == 'm³/s'


def test_convert_value_unicode_minus_is_not_stripped_into_a_positive_number():
    # before 2.4.1 the U+2212 minus was stripped and '−5' became the integer 5
    assert convert_value('−5') == '−5'


def test_convert_value_bools():
    assert convert_value('True') is True
    assert convert_value('False') is False


def test_convert_value_numbers_unchanged():
    assert convert_value('12') == 12
    assert convert_value('1.5') == 1.5
    assert convert_value('-0') is None


# --- site_list / site_info: convert ------------------------------------------------------------

def test_site_list_converts_by_default(server):
    df = web_service.site_list(BASE, HTS, location='LatLong', site_parameters=['SiteID', 'Altitude', 'Comment'])
    row = df.iloc[0]
    assert row['SiteName'] == 'Waipaoa River at Ōtāne'
    assert row['SiteID'] == 1234  # numeric text is converted, leading zero lost
    assert row['Flag'] is False or row['Flag'] == False  # noqa: E712 - pandas may box the bool
    assert row['Comment'] == 'Datum 5 m³/s note, −5 m below gauge zero'


def test_site_list_raw_strings(server):
    df = web_service.site_list(BASE, HTS, location='LatLong', site_parameters=['SiteID', 'Altitude'], convert=False)
    row = df.iloc[0]
    assert row['SiteID'] == '01234'
    assert row['Altitude'] == '7m'
    assert row['Latitude'] == '-38.4'
    assert row['Flag'] == 'False'
    assert row['FirstSynonym'] is None or pd.isna(row['FirstSynonym'])  # an empty element is missing


def test_site_list_default_converts_as_convert_value_does(server):
    # the reason convert=False exists: by default '7m' goes through convert_value, whose result
    # depends on pandas (pandas 3 parses it as a time of day, 1-01-01 00:07; pandas 2 leaves the
    # text). The raw text is pinned in test_site_list_raw_strings.
    df = web_service.site_list(BASE, HTS, site_parameters=['Altitude'])
    expected = convert_value('7m')
    assert df.iloc[0]['Altitude'] == expected
    assert type(df.iloc[0]['Altitude']) is type(expected)


def test_site_info_raw_strings(server):
    df = web_service.site_info(BASE, HTS, 'Waipaoa River at Ōtāne', convert=False)
    row = df.iloc[0]
    assert row['SiteID'] == '01234'
    assert row['Comment'] == 'Whakatāne gauge – moved 2019'
    assert row['Inactive'] == 'False'


def test_hilltop_class_passes_convert(server):
    ht = Hilltop(BASE, HTS)
    df = ht.get_site_list(site_parameters=['SiteID'], convert=False)
    assert df.iloc[0]['SiteID'] == '01234'
    info = ht.get_site_info('Waipaoa River at Ōtāne', convert=False)
    assert info.iloc[0]['SiteID'] == '01234'
    info = ht.get_site_info(convert=False)  # the all-sites path loops over the sites itself
    assert info.iloc[0]['SiteID'] == '01234'
    assert info.iloc[0]['Comment'] == 'Whakatāne gauge – moved 2019'


# --- measurement list and get_data keep text ----------------------------------------------------

def test_measurement_list_keeps_unit_text(server):
    ht = Hilltop(BASE, HTS)
    ml = ht.get_measurement_list('Waipaoa River at Ōtāne')
    assert ml.iloc[0]['Units'] == 'm³/s'


def test_get_data_reads_values(server):
    ht = Hilltop(BASE, HTS)
    df = ht.get_data('Waipaoa River at Ōtāne', 'Flow')
    assert df['Value'].tolist() == [10.5, 10.75]
    assert df['Time'].tolist() == [pd.Timestamp('2026-11-20T00:00'), pd.Timestamp('2026-11-20T00:05')]


# --- get_data: raise_errors ----------------------------------------------------------------------

def test_get_data_server_error_default_returns_empty(server):
    ht = Hilltop(BASE, HTS)
    server.responses['GetData'] = ERROR_NO_DATA
    df = ht.get_data('Waipaoa River at Ōtāne', 'Flow', from_date='2030-01-01', to_date='2030-01-02')
    assert df.empty
    assert 'Value' not in df


def test_get_data_server_error_raises_with_server_text(server):
    ht = Hilltop(BASE, HTS)
    server.responses['GetData'] = ERROR_NO_DATA
    with pytest.raises(ValueError, match='^No data from  1-Jan-2030'):
        ht.get_data('Waipaoa River at Ōtāne', 'Flow', from_date='2030-01-01', to_date='2030-01-02', raise_errors=True)


def test_get_data_unknown_measurement_default_returns_empty_without_getdata(server):
    ht = Hilltop(BASE, HTS)
    df = ht.get_data('Waipaoa River at Ōtāne', 'Bogus')
    assert df.empty
    assert 'GetData' not in [r for r, _ in server.requests]


def test_get_data_unknown_measurement_raises(server):
    ht = Hilltop(BASE, HTS)
    with pytest.raises(ValueError, match="'Bogus' is not in the MeasurementList of site 'Waipaoa River at Ōtāne'"):
        ht.get_data('Waipaoa River at Ōtāne', 'Bogus', raise_errors=True)
    assert 'GetData' not in [r for r, _ in server.requests]


def test_get_data_nested_error_and_non_hilltop_reply_raise(server):
    ht = Hilltop(BASE, HTS)
    server.responses['GetData'] = '<HilltopServer><Status><Error>Database unavailable</Error></Status></HilltopServer>'
    with pytest.raises(ValueError, match='Database unavailable'):
        ht.get_data('Waipaoa River at Ōtāne', 'Flow', raise_errors=True)
    assert ht.get_data('Waipaoa River at Ōtāne', 'Flow').empty  # the default is unchanged
    server.responses['GetData'] = '<html><head><title>404 - File or directory not found.</title></head><body/></html>'
    with pytest.raises(ValueError, match='root element is <html>'):
        ht.get_data('Waipaoa River at Ōtāne', 'Flow', raise_errors=True)
    assert ht.get_data('Waipaoa River at Ōtāne', 'Flow').empty
    server.responses['GetData'] = '<?xml version="1.0" ?><Hilltop><Agency>Test</Agency></Hilltop>'
    assert ht.get_data('Waipaoa River at Ōtāne', 'Flow', raise_errors=True).empty  # a Hilltop reply with no data
