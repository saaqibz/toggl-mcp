import os
import tempfile
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock, patch, mock_open
import yaml
import pytest

from toggle_api import TogglApi


@pytest.fixture
def api(tmp_path):
    with patch.dict(os.environ, {
        'BASEURL': 'https://api.toggl.com/api/v9/',
        'TOGGL_APIKEY': 'test_key',
        'WORKSPACE_ID': '123',
        'CACHE_FOLDER': str(tmp_path),
    }):
        yield TogglApi(created_with='test')


def make_response(json_data, status_code=200):
    resp = MagicMock()
    resp.ok = status_code < 400
    resp.status_code = status_code
    resp.json.return_value = json_data
    resp.text = str(json_data)
    return resp


class TestMe:
    @patch('toggle_api.requests.get')
    def test_returns_json(self, mock_get, api):
        data = {'id': 1, 'email': 'user@example.com'}
        mock_get.return_value = make_response(data)
        result = api.me()
        assert result == data
        mock_get.assert_called_once()


class TestGetTags:
    @patch('toggle_api.requests.get')
    def test_names_only_true(self, mock_get, api):
        mock_get.return_value = make_response([{'id': 1, 'name': 'work'}, {'id': 2, 'name': 'personal'}])
        result = api.get_tags(names_only=True)
        assert result == ['work', 'personal']

    @patch('toggle_api.requests.get')
    def test_names_only_false(self, mock_get, api):
        tags = [{'id': 1, 'name': 'work'}]
        mock_get.return_value = make_response(tags)
        result = api.get_tags(names_only=False)
        assert result == tags

    @patch('toggle_api.requests.get')
    def test_uses_cache_when_fresh(self, mock_get, api, tmp_path):
        fresh_date = datetime.now(timezone.utc).isoformat()
        cache_data = {'updatedate': fresh_date, 'data': [{'id': 99, 'name': 'cached'}]}
        cache_file = tmp_path / 'tags.yaml'
        cache_file.write_text(yaml.dump(cache_data))

        result = api.get_tags(names_only=True)

        mock_get.assert_not_called()
        assert result == ['cached']

    @patch('toggle_api.requests.get')
    def test_refreshes_stale_cache(self, mock_get, api, tmp_path):
        stale_date = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
        cache_data = {'updatedate': stale_date, 'data': [{'id': 99, 'name': 'old'}]}
        cache_file = tmp_path / 'tags.yaml'
        cache_file.write_text(yaml.dump(cache_data))

        mock_get.return_value = make_response([{'id': 1, 'name': 'fresh'}])
        result = api.get_tags(names_only=True)

        mock_get.assert_called_once()
        assert result == ['fresh']


class TestGetEntries:
    @patch('toggle_api.requests.get')
    def test_names_only_returns_set_of_descriptions(self, mock_get, api):
        entries = [
            {'description': 'coding', 'id': 1},
            {'description': 'meeting', 'id': 2},
            {'description': '', 'id': 3},  # should be excluded
        ]
        mock_get.return_value = make_response(entries)
        result = api.get_entries(names_only=True)
        assert result == {'coding', 'meeting'}

    @patch('toggle_api.requests.get')
    def test_names_only_false_returns_all(self, mock_get, api):
        entries = [{'description': 'coding', 'id': 1}]
        mock_get.return_value = make_response(entries)
        result = api.get_entries(names_only=False)
        assert result == entries


class TestPostEntry:
    @patch('toggle_api.requests.post')
    def test_posts_correct_payload(self, mock_post, api):
        mock_post.return_value = make_response({'id': 42})
        result = api.post_entry(
            description='coding',
            tag='work',
            startET='2024-01-15T09:00:00',
            endET='2024-01-15T10:00:00',
        )
        assert result == {'id': 42}
        call_kwargs = mock_post.call_args.kwargs
        payload = call_kwargs['json']
        assert payload['description'] == 'coding'
        assert payload['tags'] == ['work']
        assert payload['workspace_id'] == 123
        assert payload['created_with'] == 'test'
        assert payload['start'].endswith('Z')
        assert payload['stop'].endswith('Z')

    @patch('toggle_api.requests.post')
    def test_raises_on_error(self, mock_post, api):
        mock_post.return_value = make_response({'message': 'Unauthorized'}, status_code=403)
        with pytest.raises(Exception, match='403'):
            api.post_entry('x', 'y', '2024-01-15T09:00:00', '2024-01-15T10:00:00')


class TestGet:
    @patch('toggle_api.requests.get')
    def test_raises_on_http_error(self, mock_get, api):
        mock_get.return_value = make_response({'message': 'Not Found'}, status_code=404)
        with pytest.raises(Exception, match='404'):
            api._get('me')

    @patch('toggle_api.requests.get')
    def test_no_cache_always_fetches(self, mock_get, api):
        mock_get.return_value = make_response({'key': 'val'})
        api._get('me')
        mock_get.assert_called_once()


class TestEtToUtc:
    def test_standard_est(self):
        result = TogglApi._et_to_utc('2024-01-15T09:00:00')
        assert result == '2024-01-15T14:00:00Z'

    def test_edt_summer(self):
        result = TogglApi._et_to_utc('2024-07-15T09:00:00')
        assert result == '2024-07-15T13:00:00Z'

    def test_output_format(self):
        result = TogglApi._et_to_utc('2024-01-01T00:00:00')
        assert result.endswith('Z')
        datetime.strptime(result, '%Y-%m-%dT%H:%M:%SZ')
