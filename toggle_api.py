from datetime import datetime, timezone
from dotenv import load_dotenv
import os
import requests
from typing import Any
import yaml
from zoneinfo import ZoneInfo

class TogglApi():
    load_dotenv()
    
    def __init__(self, created_with='toggl_script'):
        self.BASEURL = os.getenv('BASEURL') or ''
        self.API_KEY = os.getenv('TOGGL_APIKEY') or ''
        self.WORKSPACE_ID = os.getenv('WORKSPACE_ID') or ''
        self.CACHE_FOLDER = os.getenv('CACHE_FOLDER') or ''
        self.created_with = created_with

    def me(self):
        return self._get('me')

    def get_tags(self, names_only=True) -> list[Any]:
        tags = self._get(f'workspaces/{self.WORKSPACE_ID}/tags', cache_path='tags.yaml')
        return [t['name'] for t in tags] if names_only else tags
    
    # Empty
    def get_projects(self) -> list[Any]:
        projects = self._get(f'workspaces/{self.WORKSPACE_ID}/projects', cache_path='projects.yaml')
        return projects
    
    def get_entries(self, names_only=True) -> set[Any]:
        entries = self._get(f'me/time_entries', cache_path=f'entries.yaml')
        return {e['description'] for e in entries if e['description'] != ''} if names_only else entries
    
    def post_entry(self, description, tag, startET, endET):
        json = {
            "workspace_id": int(self.WORKSPACE_ID),
            "description": description,
            "tags": [tag],
            "start": self._et_to_utc(startET),
            "stop": self._et_to_utc(endET),
            # "duration": 1800,
            "created_with": self.created_with,
        }
        resp = self._post(f'workspaces/{self.WORKSPACE_ID}/time_entries', json=json)
        return resp

    def _post(self, relativeUrl, json):
        url = f'{self.BASEURL}{relativeUrl}'
        print('Calling POST:', url)
        response = requests.post(url, json=json, auth=(self.API_KEY, 'api_token'))
        if not response.ok:
            raise Exception(f'Error {response.status_code}: {response.text}')
        return response.json()
    
    def _get(self, relativeUrl, cache_path=''):
        use_cache = len(cache_path) > 0
        if use_cache:
            cache_path=f'{self.CACHE_FOLDER}/{cache_path}'
        
        # Fetch from Cache
        if use_cache and os.path.exists(cache_path):
            with open(cache_path, 'r') as f:
                cache = yaml.safe_load(f)
            updated = datetime.fromisoformat(cache['updatedate'])
            # Refresh if more than a day
            if (datetime.now(timezone.utc) - updated).total_seconds() < 86400:
                return cache['data']

        # Fetch from API
        url = f'{self.BASEURL}{relativeUrl}'
        print('Calling GET:', url)
        response = requests.get(url, auth=(self.API_KEY, 'api_token'))
        if not response.ok:
            raise Exception(f'Error {response.status_code}: {response.text}')
        respJson = response.json()

        # Save to Cache
        if use_cache:
            with open(cache_path, 'w') as f:
                yaml.dump({'updatedate': datetime.now(timezone.utc).isoformat(), 'data': respJson}, f)
        return respJson
    
    @staticmethod
    def _et_to_utc(dt_str):
        """Convert 'YYYY-MM-DDTHH:MM:SS' Eastern Time to UTC ISO string."""
        et = datetime.fromisoformat(dt_str).replace(tzinfo=ZoneInfo("America/New_York"))
        return et.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    