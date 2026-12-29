"""Validate manual analytics. A snapshot belongs to one export and one post age."""
import math


def validate_exports(exports):
    if not isinstance(exports, list) or not all(isinstance(x, dict) for x in exports):
        raise ValueError('Check the list of exports.')
    for item in exports:
        if 'insights' not in item:
            continue
        rows = item['insights']
        if not isinstance(rows, list) or len(rows) > 3 or not item.get('id'):
            raise ValueError('Choose a saved export and up to three reporting windows.')
        seen = set()
        for row in rows:
            if not isinstance(row, dict) or set(row) - {'hours', 'reach', 'watch', 'skip', 'shares', 'saves'}:
                raise ValueError('Check the audience measurements.')
            hours = row.get('hours')
            if type(hours) is not int or hours not in (24, 72, 168) or hours in seen:
                raise ValueError('Record one result per export at 24 hours, 72 hours or seven days.')
            seen.add(hours)
            if type(row.get('reach')) is not int or not 1 <= row['reach'] <= 2**53 - 1:
                raise ValueError('Enter a positive number of accounts reached.')
            if not {'watch', 'skip', 'shares', 'saves'}.intersection(row):
                raise ValueError('Add at least one audience measurement.')
            for field in ('shares', 'saves'):
                if field in row and (type(row[field]) is not int or not 0 <= row[field] <= 2**53 - 1):
                    raise ValueError('Shares and saves must be nonnegative whole numbers.')
            for field in ('watch', 'skip'):
                if field in row:
                    value = row[field]
                    # Replays can make average watch time longer than the reel itself.
                    if type(value) not in (int, float) or not 0 <= value <= (100 if field == 'skip' else 2**53 - 1) or not math.isfinite(value):
                        raise ValueError('Check average watch time in seconds and skip rate from 0 to 100.')
