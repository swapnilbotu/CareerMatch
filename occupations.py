"""Explicit O*NET-SOC lookup codes for each catalog role.

Some specialized job titles do not have their own occupational series. Their
closest relevant O*NET occupation is shown as a labeled proxy, never as exact
role-specific wage or projection data.
Sources: https://www.onetonline.org/find/family?f=15 and O*NET job-family pages.
"""
OCCUPATIONS = {
    "software-developer": "15-1252.00",
    "full-stack-developer": "15-1254.00",
    "mobile-app-developer": "15-1252.00",
    "devops-engineer": "15-1252.00",
    "data-scientist": "15-2051.00",
    "data-engineer": "15-1243.00",
    "machine-learning-engineer": "15-1252.00",
    "business-intelligence-analyst": "15-2051.01",
    "statistician": "15-2041.00",
    "big-data-engineer": "15-1243.01",
    "cybersecurity-analyst": "15-1212.00",
    "security-engineer": "15-1299.05",
    "penetration-tester": "15-1299.04",
    "information-security-officer": "15-1299.05",
    "cloud-architect": "15-1299.08",
    "cloud-engineer": "15-1299.08",
    "cloud-security-engineer": "15-1299.05",
    "cloud-administrator": "15-1244.00",
    "ai-research-scientist": "15-1221.00",
    "natural-language-processing-engineer": "15-1252.00",
    "computer-vision-engineer": "15-1252.00",
    "robotics-engineer": "17-2199.08",
    "game-developer": "15-1252.00",
    "game-designer": "15-1255.01",
    "game-programmer": "15-1252.00",
    "3d-artist-games": "27-1014.00",
    "frontend-developer": "15-1254.00",
    "backend-developer": "15-1252.00",
    "full-stack-web-developer": "15-1254.00",
    "web-designer": "15-1255.00",
    "ui-ux-designer": "15-1255.00",
    "blockchain-developer": "15-1299.07",
    "cryptocurrency-analyst": "13-2051.00",
    "smart-contract-auditor": "15-1299.05",
    "decentralized-application-dapp-developer": "15-1299.07",
    "iot-solutions-architect": "15-1299.08",
    "embedded-systems-engineer": "17-2061.00",
    "iot-hardware-engineer": "17-2061.00",
    "iot-data-scientist": "15-2051.00",
}
