import logging

from apscheduler.schedulers.blocking import BlockingScheduler
from django.conf import settings
from django.core.management import call_command
from django_apscheduler.jobstores import DjangoJobStore
from django_rq import get_queue


logger = logging.getLogger(__name__)

queue = get_queue(name="default", is_async=settings.QUEUE_SCHEDULED_TASKS)

# NB VERY IMPORTANT - this is a blocking process, so must NEVER be
# called from anywhere other than the run_scheduled_tasks command.
scheduler = BlockingScheduler(timezone=settings.TIME_ZONE)
scheduler.add_jobstore(DjangoJobStore(), "default")


@scheduler.scheduled_job("interval", minutes=30, id="update_weather")
def schedule_update_weather():
    call_command("update_weather")


@scheduler.scheduled_job("interval", minutes=5, id="update_voltage")
def schedule_update_voltage():
    call_command("update_voltage")


@scheduler.scheduled_job("interval", hours=4, id="update_exchange_rates")
def schedule_update_exchange_rates():
    call_command("update_exchange_rates")


@scheduler.scheduled_job("interval", minutes=15, id="fetch_traffic")
def schedule_fetch_traffic():
    call_command("fetch_traffic")


@scheduler.scheduled_job("interval", minutes=1, id="update_relays", max_instances=1)
def schedule_update_relays():
    """Recompute relay state/mode every minute so cycle-window edges reach the audit log.

    Clock-based rules (20-minute cycle windows, schedules) flip the target without a physical
    relay change; Coruscant only reports physical changes, so without this tick `CYCLE` would
    stay persisted past its window in `RelayLog` and the `/relays` breakdown.
    """
    from odin.apps.relays.services import update_relay_states

    try:
        update_relay_states()
    except Exception:
        logger.exception("Relay state update failed")


@scheduler.scheduled_job("interval", hours=1, id="log_boiler_status", max_instances=1)
def schedule_log_boiler_status():
    """Store an hourly snapshot of the boiler's mode and setpoints.

    The snapshot is enqueued on the RQ `default` queue and written by the worker
    (`manage.py rqworker default`) instead of running inline in the blocking scheduler.
    `max_instances=1` prevents overlap, and any enqueue failure is logged and swallowed so
    the scheduler process keeps running; the next tick retries.
    """
    from odin.apps.boiler.services.log import log_boiler_status

    try:
        queue.enqueue(log_boiler_status)
    except Exception:
        logger.exception("Boiler log job could not be enqueued")


# @scheduler.scheduled_job("interval", minutes=5, id="update_boiler_mode", max_instances=1)
# def schedule_update_boiler_mode():
#     """React to pump/weather changes within minutes.

#     Uses an interval trigger so the fire time is relative to the previous run:
#     DST transitions in ``settings.TIME_ZONE`` shift the wall-clock time but
#     never skip or duplicate a tick. ``max_instances=1`` prevents overlap, and
#     the ebusd write is additionally serialized by ``BOILER_LOCK_FILE``. While
#     the weekly boiling override (Sat 01:00-02:00) is active the controller
#     skips, so the scheduled hot-water cycle is never fought.
#     ``scheduled_job`` always registers with ``replace_existing=True``, so a
#     scheduler restart picks up the latest definition.

#     The controller must never take down the blocking scheduler process, so any
#     error (ebusd unavailable, DB read failure, unexpected mode) is logged and
#     swallowed; the next tick retries.
#     """
#     from odin.apps.boiler.services.controller import run_boiler_mode_controller

#     try:
#         run_boiler_mode_controller()
#     except Exception:
#         logger.exception("Boiler mode controller failed")


# @scheduler.scheduled_job("interval", minutes=settings.VIDEO_SCAN_INTERVAL, id="video_scan", max_instances=1)
# def schedule_video_scan():
#     """Reconcile the video library and advance the metadata/trailer pipeline.
#
#     `max_instances=1` keeps a slow trailer download from stacking up behind the next tick; the
#     per-run batch size (`VIDEO_SCAN_BATCH_SIZE`) bounds how much work one tick can do.
#     """
#     call_command("video_scan")
