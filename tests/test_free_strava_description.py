import os
import sys
import unittest
from unittest import mock

# Keep test runners consistent regardless of how they resolve imports.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

import free_strava


EDIT_PAGE = """
<html><body>
<input name="authenticity_token" value="tok">
<script>var athleteId = 42;</script>
<form class="edit_activity" action="/activities/1" method="post">
  <input name="_method" value="patch">
  <input name="activity[name]" value="old name">
</form>
<div data-react-class='ActivityDescriptionEdit' data-react-props='%s'></div>
</body></html>
"""


def fake_response(text):
    response = mock.Mock()
    response.ok = True
    response.text = text
    return response


class FreeStravaDescriptionTests(unittest.TestCase):
    def edit(self, props_json, description):
        session = mock.Mock()
        session.get.return_value = fake_response(EDIT_PAGE % props_json)
        session.post.return_value = fake_response("")
        free_strava.update_activity(session, '1', description=description)
        return session

    def test_description_merged_with_existing_text(self):
        session = self.edit('{"activityDescription":"existing note"}', 'new desc')

        session.post.assert_called_once()
        data = session.post.call_args.kwargs['data']
        self.assertEqual('new desc\n\nexisting note', data['activity[description]'])

    def test_description_left_alone_when_already_present(self):
        session = self.edit('{"activityDescription":"route\\nnew desc\\nmore"}', 'new desc')

        session.post.assert_not_called()

    def test_description_set_when_no_existing_text(self):
        session = self.edit('{"activityDescription":""}', 'new desc')

        session.post.assert_called_once()
        data = session.post.call_args.kwargs['data']
        self.assertEqual('new desc', data['activity[description]'])


if __name__ == "__main__":
    unittest.main()
