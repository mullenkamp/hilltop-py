# -*- coding: utf-8 -*-
"""
Created on Tue May 29 10:12:11 2018

@author: MichaelEK
"""
import logging

import pandas as pd
import numpy as np
from pydantic import ValidationError
from hilltoppy.utils import convert_value, DataSource, Measurement, get_hilltop_xml, build_url

logger = logging.getLogger(__name__)

########################################
### Parameters

not_implemented_types = ['HydSection', 'HydFacecard']
date_columns = ['From', 'To', 'VMStart', 'VMFinish']


########################################
### Functions


def _measurement_fields(element, name_tag):
    """
    The fields of a Measurement (MeasurementList) or ItemInfo (GetData) element, as the text the server sent. The Measurement model converts the numbers and dates. convert_value must not be used here: it reads the units m2 and m3 as a time of day, and a name such as 1080 as a number.
    """
    m_dict = {c.tag: c.text for c in element if c.text is not None}

    f_text_list = m_dict.get('Format', '').split('.')
    m_dict['Precision'] = len(f_text_list[1]) if len(f_text_list) == 2 else 0
    m_dict['MeasurementName'] = m_dict.pop(name_tag)

    return m_dict


def _check_dates(row):
    """
    Raise a ValueError for a date that pandas cannot hold (before 1677 in pandas 2), so that it costs its own row and not the whole site.
    """
    for col in date_columns:
        if col in row:
            pd.to_datetime(row[col], format='ISO8601')


def _reason(err):
    """
    One line saying why a datasource or measurement could not be read.
    """
    if isinstance(err, ValidationError):
        return '; '.join(f"{e['loc'][0]}: {e['msg']}" + ('' if e['type'] == 'missing' else f" (got {e['input']!r})") for e in err.errors())

    return f'{type(err).__name__}: {err}'.splitlines()[0]


def site_list(base_url, hts, location=None, measurement=None, collection=None, site_parameters=None, timeout=60, convert=True, **kwargs):
    """
    SiteList request function. Returns a list of sites associated with the hts file.

    Parameters
    ----------
    base_url : str
        root Hilltop url str.
    hts : str
        hts file name including the .hts extension.
    location : str or bool
        Should the location be returned? Only applies to the SiteList request. 'Yes' returns the Easting and Northing, while 'LatLong' returns NZGD2000 lat lon coordinates.
    collection : str
        Get site list via a collection.
    site_parameters : list
        A list of the site parameters to be returned with the SiteList request. Make a call to site_info to find all of the possible options.
    timeout : int
        The http request timeout in seconds.
    convert : bool
        If True (the default), each value is passed through ``convert_value``, which turns numeric and date-like text into numbers and Timestamps. If False, each value is the element's raw text (None when empty), so identifiers such as ``"01234"`` and text such as ``"7m"`` come back unchanged.
    **kwargs
        Optional keyword arguments passed to requests.

    Returns
    -------
    DataFrame
    """
    url = build_url(base_url, hts, 'SiteList', location=location, measurement=measurement, collection=collection, site_parameters=site_parameters)
    tree1 = get_hilltop_xml(url, timeout=timeout, **kwargs)

    site_tree = tree1.findall('Site')

    if site_tree:
        sites_list = []
        for s in site_tree:
            name = s.attrib['Name']
            site_dict = {'SiteName': name}
            for data in s:
                site_dict[data.tag] = convert_value(data.text) if convert else data.text
            sites_list.append(site_dict)

        sites_df = pd.DataFrame(sites_list)
    else:
        sites_df = pd.DataFrame(columns=['SiteName'])

    return sites_df


def site_info(base_url, hts, site, timeout=60, convert=True, **kwargs):
    """
    SiteInfo request function. Returns all of the site data for a specific site. The Hilltop sites table has tons of fields, so you never know what you're going to get.

    Parameters
    ----------
    base_url : str
        root Hilltop url str.
    hts : str
        hts file name including the .hts extension.
    site : str or None
        The site to be extracted.
    timeout : int
        The http request timeout in seconds.
    convert : bool
        If True (the default), each value is passed through ``convert_value``, which turns numeric and date-like text into numbers and Timestamps. If False, each value is the element's raw text (None when empty), so identifiers such as ``"01234"`` and text such as ``"7m"`` come back unchanged.
    **kwargs
        Optional keyword arguments passed to requests.

    Returns
    -------
    DataFrame
    """
    url = build_url(base_url, hts, 'SiteInfo', site=site)
    tree1 = get_hilltop_xml(url, timeout=timeout, **kwargs)

    site_tree = tree1.find('Site')

    if site_tree is not None:
        data_dict = {'SiteName': site}
        for data in site_tree:
            key = data.tag
            if data.text is not None:
                val = convert_value(data.text) if convert else data.text

                data_dict[key] = val

        site_df = pd.DataFrame([data_dict])
    else:
        site_df = pd.DataFrame(columns=['SiteName'])

    return site_df


def collection_list(base_url, hts, timeout=60, **kwargs):
    """
    CollectionList request function. Returns a frame of collection and site names associated with the hts file.

    Parameters
    ----------
    base_url : str
        root Hilltop url str.
    hts : str
        hts file name including the .hts extension.
    timeout : int
        The http request timeout in seconds.
    **kwargs
        Optional keyword arguments passed to requests.

    Returns
    -------
    DataFrame
    """
    url = build_url(base_url, hts, 'CollectionList')
    tree1 = get_hilltop_xml(url, timeout=timeout, **kwargs)

    collection_tree = tree1.findall('Collection')

    if collection_tree:
        collection_list = []
        for colitem in collection_tree:
            colname = colitem.attrib['Name']
            data_list = []
            for site in colitem:
                row = dict([(col.tag, col.text) for col in site if col.text is not None])
                # if 'Measurement' in row:
                #     row['Measurement'] = row['Measurement'].lower()
                data_list.append(row)
            col_df = pd.DataFrame(data_list)
            col_df['CollectionName'] = colname
            collection_list.append(col_df)
        collection_df = pd.concat(collection_list).reset_index(drop=True).rename(columns={'Measurement': 'MeasurementName', 'Filename': 'FileName'})
    else:
        collection_df = pd.DataFrame(columns=['SiteName', 'MeasurementName', 'CollectionName', 'FileName'])

    return collection_df


def measurement_list(base_url, hts, site, measurement=None, timeout=60, **kwargs):
    """
    Function to query a Hilltop server for the measurement summary of a site.

    Every time series type, data type and interpolation is returned, whatever its name. A datasource or measurement that cannot be read is left out with a logged warning that names it, and the rest of the site is returned. Three kinds of datasource are left out without a warning: those with no data type that the server marks NoData, and the HydSection and HydFacecard data types, which have not been implemented.

    Parameters
    ----------
    base_url : str
        root Hilltop url str.
    hts : str
        hts file name including the .hts extension. Even if the file to be accessed is a dsn file, it must still have an hts extension for the web service.
    site : str or None
        The site to be extracted.
    measurement : str or None
        The measurement type name.
    timeout : int
        The http request timeout in seconds.
    **kwargs
        Optional keyword arguments passed to requests.

    Returns
    -------
    DataFrame
    """
    ### Make url
    url = build_url(base_url, hts, 'MeasurementList', site, measurement)

    ### Request data and load in xml
    tree1 = get_hilltop_xml(url, timeout=timeout, **kwargs)

    if tree1.find('Error') is not None:
        raise ValueError(f"No results returned from URL request: {tree1.find('Error').text}")
    data_sources = tree1.findall('DataSource')

    ### Extract data into list of dict - to represent the Hilltop structure
    data_list = []

    for d in data_sources:
        ds_dict = {c.tag: c.text for c in d if c.text is not None}
        data_type = ds_dict.get('DataType')

        ## The only datasources left out without a warning
        if data_type in not_implemented_types or (data_type is None and d.find('NoData') is not None):
            continue

        try:
            ds_dict['SiteName'] = site
            ds_dict['DataSourceName'] = d.attrib['Name']
            ds_dict1 = DataSource(**ds_dict).model_dump(exclude_none=True, mode='json')
            _check_dates(ds_dict1)
        except Exception as err:
            logger.warning('Site %r: datasource %r (%s/%s) could not be read and is left out: %s', site, d.attrib.get('Name'), ds_dict.get('TSType'), data_type, _reason(err))
            continue

        for m in d.findall('Measurement'):
            try:
                m_dict1 = Measurement(**_measurement_fields(m, 'RequestAs')).model_dump(exclude_none=True, mode='json')
                _check_dates(m_dict1)
            except Exception as err:
                logger.warning('Site %r: measurement %r of datasource %r (%s/%s) could not be read and is left out: %s', site, m.findtext('RequestAs') or m.attrib.get('Name'), d.attrib['Name'], ds_dict['TSType'], data_type, _reason(err))
                continue

            m_dict1.update(ds_dict1)
            data_list.append(m_dict1)

    ## Convert output
    if data_list:
        output1 = pd.DataFrame(data_list)

        for col in date_columns:
            if col in output1:
                output1[col] = pd.to_datetime(output1[col], format='ISO8601')

        output1 = output1.set_index(['SiteName', 'MeasurementName']).reset_index()
    else:
        output1 = pd.DataFrame(columns=['SiteName', 'MeasurementName'])

    return output1


def get_data(base_url, hts, site, measurement, from_date=None, to_date=None, agg_method=None, agg_interval=None, alignment='00:00', quality_codes=False, apply_precision=False, tstype=None, timeout=60, **kwargs):
    """
    Function to query a Hilltop web server for time series data associated with a Site and Measurement.

    Parameters
    ----------
    base_url : str
        root Hilltop url str.
    hts : str
        hts file name including the .hts extension. Even if the file to be accessed is a dsn file, it must still have an hts extension for the web service.
    request : str
        The function request.
    site : str or None
        The site to be extracted.
    measurement : str or None
        The measurement type name.
    from_date : str or None
        The start date in the format 2001-01-01. None will put it to the beginning of the time series.
    to_date : str or None
        The end date in the format 2001-01-01. None will put it to the end of the time series.
    agg_method : str
        The aggregation method to resample the data. e.g. Average, Total, Moving Average, Extrema.
    agg_interval : str
        The aggregation interval for the agg_method. e.g. '1 day', '1 week', '1 month'.
    alignment : str
        The start time alignment when agg_method is not None.
    quality_codes : bool
        Should the quality codes get returned?
    apply_precision : bool
        Should the precision according to Hilltop be applied to the data? Only use True if you're confident that Hilltop stores the correct precision, because it is not always correct.
    tstype : str or None
        The time series type; one of Standard, Check, or Quality.
    timeout : int
        The http request timeout in seconds.
    **kwargs
        Optional keyword arguments passed to requests.

    Returns
    -------
    DataFrame
    """
    ### Make url
    url = build_url(base_url=base_url, hts=hts, request='GetData', site=site, measurement=measurement, from_date=from_date, to_date=to_date, agg_method=agg_method, agg_interval=agg_interval, alignment=alignment, quality_codes=quality_codes, tstype=tstype)

    ### Request data and load in xml
    tree1 = get_hilltop_xml(url, timeout=timeout, **kwargs)

    if tree1.find('Error') is not None:
        raise ValueError(tree1.find('Error').text)
    meas1 = tree1.find('Measurement')

    if meas1 is not None:
        ## Parse the data source and associated measurements
        ds = meas1.find('DataSource')
        ds_dict = {c.tag: c.text for c in ds if c.text is not None}
        ds_dict['SiteName'] = site
        data_source_name = ds.attrib['Name']

        if ds_dict['DataType'] in not_implemented_types:
            raise NotImplementedError(' and '.join(not_implemented_types) +  ' Data Types have not been implemented.')

        ds_dict['DataSourceName'] = data_source_name
        ds_dict1 = DataSource(**ds_dict).model_dump(exclude_none=True, mode='json')

        ## Get the measurement info
        measurements = ds.findall('ItemInfo')

        for m in measurements:
            m_dict = _measurement_fields(m, 'ItemName')

            if measurement.lower() == m_dict['MeasurementName'].lower():
                m_dict['Item'] = int(m.attrib['ItemNumber'])

                m_dict1 = Measurement(**m_dict).model_dump(exclude_none=True, mode='json')

                ds_dict1.update(m_dict1)

        ## Check if the measurement actually came through with the GetData request
        ## Hilltop seems oddly inconsistant when it returns the measurements...
        ## If not, then get the measurement data from the measurement_list function
        if 'Item' not in ds_dict1:
            ml = measurement_list(base_url, hts, site, measurement=measurement, timeout=timeout, **kwargs)
            rows = [m for m in ml.to_dict('records') if m['MeasurementName'].lower() == measurement.lower()]

            ## A check series can share a standard series' name, so the row of the reply's own type goes last and wins
            reply_type = ds_dict1['TSType']
            rows.sort(key=lambda m: m['TSType'] == reply_type)
            for m in rows:
                ds_dict1.update({k: v for k, v in m.items() if pd.notna(v)})

            if 'Item' not in ds_dict1:
                raise ValueError(f'Measurement {measurement!r} is not in the MeasurementList of site {site!r}.')

        ## Parse the ts data
        item_num = str(int(ds_dict1['Item']))  # a float when another measurement of the site has no Item
        data1 = meas1.find('Data').findall('E')

        data_list = []
        append = data_list.append

        for val in data1:
            time = val.find('T').text

            val_dict = {'Time': time}

            censor_code = None
            if ds_dict1['DataType'] == 'WQData':
                v1 = convert_value(val.find('Value').text)
                if isinstance(v1, str):
                    if '<' in v1:
                        censor_code = 'less_than'
                        v1 = convert_value(v1[1:])
                    elif '>' in v1:
                        censor_code = 'greater_than'
                        v1 = convert_value(v1[1:])

                qual_code = val.find('QualityCode')
            elif ds_dict1['DataType'] == 'WQSample':
                v1 = None
                qual_code = None
            else:
                v1 = convert_value(val.find('I' + item_num).text)
                qual_code = val.find('Q' + item_num)

            if apply_precision and isinstance(v1, (int, float)) and (censor_code is None):
                v1 = np.round(v1, ds_dict1['Precision'])
                if ds_dict1['Precision'] == 0:
                    v1 = int(v1)

            if v1 is not None:
                val_dict['Value'] = v1
            if censor_code is not None:
                val_dict['CensorCode'] = censor_code

            params = val.findall('Parameter')

            if params:
                for param in params:
                    p_name = param.attrib['Name']
                    p_val = convert_value(param.attrib['Value'])
                    val_dict[p_name] = p_val

            if qual_code is not None:
                val_dict['QualityCode'] = convert_value(qual_code.text)

            append(val_dict)

        output1 = pd.DataFrame(data_list)
        output1['Time'] = pd.to_datetime(output1['Time'])
        output1['SiteName'] = site
        output1['MeasurementName'] = measurement
        output1 = output1.set_index(['SiteName', 'MeasurementName', 'Time']).reset_index()

        if 'CensorCode' in output1:
            output1.loc[output1['CensorCode'].isnull(), 'CensorCode'] = 'not_censored'

    else:
        output1 = pd.DataFrame(columns=['SiteName', 'MeasurementName', 'Time'])

    return output1
