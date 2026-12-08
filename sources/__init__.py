from typing import Dict, List

from config.settings import load_sources_config
from sources.arbeitnow_source import ArbeitnowSource
from sources.ashby_source import AshbySource
from sources.base_source import JobSourceAdapter
from sources.greenhouse_source import GreenhouseSource
from sources.lever_source import LeverSource
from sources.linkedin_public_source import LinkedInPublicSource
from sources.mnc_career_source import MNCCareerSource
from sources.remotive_source import RemotiveSource
from sources.smartrecruiters_source import SmartRecruitersSource

ALL_SOURCE_CLASSES: Dict[str, type[JobSourceAdapter]] = {
    "greenhouse": GreenhouseSource,
    "lever": LeverSource,
    "ashby": AshbySource,
    "smartrecruiters": SmartRecruitersSource,
    "remotive": RemotiveSource,
    "arbeitnow": ArbeitnowSource,
    "linkedin_public": LinkedInPublicSource,
    "mnc_careers": MNCCareerSource,
}


def get_enabled_platform_sources() -> List[JobSourceAdapter]:
    cfg = load_sources_config()
    enabled_names = {
        s["name"] for s in cfg.get("sources", []) if s.get("enabled", True) and s["name"] != "mnc_careers"
    }
    return [cls() for name, cls in ALL_SOURCE_CLASSES.items() if name in enabled_names]


def get_mnc_source() -> MNCCareerSource:
    return MNCCareerSource()
