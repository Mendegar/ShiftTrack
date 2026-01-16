from google.oauth2.credentials import Credentials
from google.oauth2.service_account import Credentials as ServiceAccountCredentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from typing import List, Dict, Optional
import logging
from app.config import settings
from app.db.models import Shift
from datetime import datetime
import os

logger = logging.getLogger(__name__)


class GoogleSheetsService:
    def __init__(self):
        self.credentials = None
        self.service = None
        self.spreadsheet_id = settings.google_sheets_spreadsheet_id
        
        if settings.google_sheets_credentials_path and os.path.exists(settings.google_sheets_credentials_path):
            self._load_credentials()
    
    def _load_credentials(self):
        """Load credentials from JSON file"""
        try:
            self.credentials = ServiceAccountCredentials.from_service_account_file(
                settings.google_sheets_credentials_path,
                scopes=['https://www.googleapis.com/auth/spreadsheets']
            )
            self.service = build('sheets', 'v4', credentials=self.credentials)
        except Exception as e:
            logger.error(f"Failed to load Google Sheets credentials: {e}")
    
    def _format_shift_row(self, shift: Shift) -> List[str]:
        """Format shift data as row for Google Sheets"""
        user_name = shift.user.full_name or f"User {shift.user.id}"
        object_name = shift.object.name or f"Object {shift.object.id}"
        
        start_date = shift.start_time.strftime("%Y-%m-%d") if shift.start_time else ""
        start_time = shift.start_time.strftime("%H:%M:%S") if shift.start_time else ""
        end_date = shift.end_time.strftime("%Y-%m-%d") if shift.end_time else ""
        end_time = shift.end_time.strftime("%H:%M:%S") if shift.end_time else ""
        
        duration_hours = shift.duration_minutes / 60 if shift.duration_minutes else 0
        
        return [
            user_name,
            object_name,
            start_date,
            start_time,
            end_date if end_date else start_date,
            end_time,
            f"{duration_hours:.2f}",
            str(float(shift.start_latitude)) if shift.start_latitude else "",
            str(float(shift.start_longitude)) if shift.start_longitude else "",
            shift.start_video_url or "",
            shift.end_video_url or ""
        ]
    
    async def export_shifts(self, shifts: List[Shift], sheet_name: str = "Shifts") -> bool:
        """Export shifts to Google Sheets"""
        if not self.service or not self.spreadsheet_id:
            logger.error("Google Sheets service not configured")
            return False
        
        try:
            # Prepare data
            headers = [
                "Сотрудник", "Объект", "Дата", "Начало", "Дата окончания", "Окончание",
                "Часы", "Широта начала", "Долгота начала", "Видео старт", "Видео финиш"
            ]
            
            rows = [headers]
            for shift in shifts:
                rows.append(self._format_shift_row(shift))
            
            # Check if sheet exists, create if not
            spreadsheet = self.service.spreadsheets().get(spreadsheetId=self.spreadsheet_id).execute()
            sheet_names = [sheet['properties']['title'] for sheet in spreadsheet.get('sheets', [])]
            
            if sheet_name not in sheet_names:
                # Create new sheet
                requests = [{
                    'addSheet': {
                        'properties': {
                            'title': sheet_name
                        }
                    }
                }]
                self.service.spreadsheets().batchUpdate(
                    spreadsheetId=self.spreadsheet_id,
                    body={'requests': requests}
                ).execute()
            
            # Clear existing data and write new data
            range_name = f"{sheet_name}!A1"
            body = {
                'values': rows
            }
            
            result = self.service.spreadsheets().values().update(
                spreadsheetId=self.spreadsheet_id,
                range=range_name,
                valueInputOption='RAW',
                body=body
            ).execute()
            
            logger.info(f"Exported {len(shifts)} shifts to Google Sheets")
            return True
            
        except HttpError as e:
            logger.error(f"Failed to export to Google Sheets: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error exporting to Google Sheets: {e}")
            return False