import configparser
import os

def read_conf_file_ext(conffile, appid):
    config = configparser.ConfigParser()
    config.read(conffile, encoding='utf-8')
    
    map_confpar = {}
    default_section = 'default'
    
    app_section = f'set{appid}'
    if app_section in config.sections():
        section = app_section
    else:
        section = default_section
    
    for key, value in config.items(section):
        map_confpar[key] = value
    
    return map_confpar