from __future__ import annotations

import random
from datetime import datetime, timedelta


class HumanScheduler:

    def next_post_time(self):

        now = datetime.utcnow()

        delay_minutes = random.randint(15, 120)

        return now + timedelta(minutes=delay_minutes)

    def should_post_now(self):

        hour = datetime.utcnow().hour

        # Avoid posting at weird hours
        if hour < 9 or hour > 23:
            return False

        return True