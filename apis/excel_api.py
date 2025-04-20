import pandas as pd
import openpyxl
import os
from typing import Dict, Union, Optional, Any


class ExcelAPI:
    """
    A simplified class to handle Excel file operations focused on data editing.
    """
    
    def __init__(self, file_path: str = None):
        """
        Initialize ExcelAPI with an optional file path.
        
        Args:
            file_path (str, optional): Path to an Excel file. Defaults to None.
        """
        self.file_path = file_path
        self.workbook = None
        self.dataframes = {}
        
    def read_excel(self, sheet_name=None, header=0, usecols=None, skiprows=None) -> Union[pd.DataFrame, Dict[str, pd.DataFrame]]:
        """
        Read data from Excel file into pandas DataFrame.
        
        Args:
            sheet_name: String or list of strings for sheet names to read. None reads all sheets.
            header (int): Row number to use as column names (0-indexed). Default 0.
            usecols: Which columns to read. None reads all columns.
            skiprows: Rows to skip at the start (0-indexed). None doesn't skip.
            
        Returns:
            DataFrame or dict of DataFrames if multiple sheets
        """
        if not self.file_path:
            raise ValueError("File path is not specified")
            
        try:
            data = pd.read_excel(
                self.file_path, 
                sheet_name=sheet_name, 
                header=header, 
                usecols=usecols, 
                skiprows=skiprows
            )
            
            if isinstance(data, dict):
                self.dataframes = data
                return data
            else:
                sheet_name = sheet_name if sheet_name is not None else 0
                self.dataframes[sheet_name] = data
                return data
        except Exception as e:
            raise Exception(f"Failed to read Excel file: {str(e)}")
    
    def write_dataframe_to_excel(self, df: pd.DataFrame, file_path: str = None, sheet_name: str = "Sheet1", 
                                 index: bool = False, header: bool = True, startrow: int = 0, startcol: int = 0) -> str:
        """
        Write DataFrame to Excel file.
        
        Args:
            df (DataFrame): Pandas DataFrame to write
            file_path (str, optional): Output Excel file path. Uses self.file_path if None.
            sheet_name (str): Name of the sheet to write to. Default "Sheet1".
            index (bool): Whether to write row indices. Default False.
            header (bool): Whether to write column headers. Default True.
            startrow (int): Start row (0-indexed). Default 0.
            startcol (int): Start column (0-indexed). Default 0.
            
        Returns:
            str: Path to the written Excel file
        """
        file_path = file_path or self.file_path
        if not file_path:
            raise ValueError("File path is not specified")
        
        try:
            with pd.ExcelWriter(file_path, engine='openpyxl', mode='w' if not os.path.exists(file_path) else 'a') as writer:
                df.to_excel(writer, sheet_name=sheet_name, index=index, header=header, 
                           startrow=startrow, startcol=startcol)
            return file_path
        except Exception as e:
            raise Exception(f"Failed to write to Excel file: {str(e)}")
    
    def write_multiple_dataframes(self, dfs: Dict[str, pd.DataFrame], file_path: str = None, index: bool = False) -> str:
        """
        Write multiple DataFrames to different sheets in the same Excel file.
        
        Args:
            dfs (Dict): Dictionary mapping sheet names to DataFrames
            file_path (str, optional): Output Excel file path. Uses self.file_path if None.
            index (bool): Whether to write row indices. Default False.
            
        Returns:
            str: Path to the written Excel file
        """
        file_path = file_path or self.file_path
        if not file_path:
            raise ValueError("File path is not specified")
            
        try:
            with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
                for sheet_name, df in dfs.items():
                    df.to_excel(writer, sheet_name=sheet_name, index=index)
            return file_path
        except Exception as e:
            raise Exception(f"Failed to write to Excel file: {str(e)}")
    
    def load_workbook(self, file_path: str = None) -> openpyxl.Workbook:
        """
        Load an Excel workbook using openpyxl for advanced operations.
        
        Args:
            file_path (str, optional): Path to Excel file. Uses self.file_path if None.
            
        Returns:
            openpyxl Workbook object
        """
        file_path = file_path or self.file_path
        if not file_path:
            raise ValueError("File path is not specified")
            
        try:
            if os.path.exists(file_path):
                self.workbook = openpyxl.load_workbook(file_path)
            else:
                self.workbook = openpyxl.Workbook()
            return self.workbook
        except Exception as e:
            raise Exception(f"Failed to load workbook: {str(e)}")
    
    def create_new_workbook(self) -> openpyxl.Workbook:
        """
        Create a new Excel workbook.
        
        Returns:
            openpyxl Workbook object
        """
        self.workbook = openpyxl.Workbook()
        return self.workbook
    
    def save_workbook(self, file_path: str = None) -> str:
        """
        Save the current workbook to file.
        
        Args:
            file_path (str, optional): Path to save the Excel file. Uses self.file_path if None.
            
        Returns:
            str: Path to the saved Excel file
        """
        file_path = file_path or self.file_path
        if not file_path:
            raise ValueError("File path is not specified")
            
        if self.workbook:
            try:
                self.workbook.save(file_path)
                return file_path
            except Exception as e:
                raise Exception(f"Failed to save workbook: {str(e)}")
        else:
            raise ValueError("No workbook is loaded or created")
    
    def get_cell_value(self, row: int, column: int, sheet_name: str = None) -> Any:
        """
        Get value of a specific cell.
        
        Args:
            row (int): Row number (1-indexed)
            column (int): Column number (1-indexed)
            sheet_name (str, optional): Sheet name. Uses active sheet if None.
            
        Returns:
            Value of the cell
        """
        if not self.workbook:
            raise ValueError("No workbook is loaded or created")
            
        ws = self.workbook[sheet_name] if sheet_name else self.workbook.active
        return ws.cell(row=row, column=column).value
    
    def set_cell_value(self, row: int, column: int, value: Any, sheet_name: str = None) -> None:
        """
        Set value of a specific cell.
        
        Args:
            row (int): Row number (1-indexed)
            column (int): Column number (1-indexed)
            value: Value to set
            sheet_name (str, optional): Sheet name. Uses active sheet if None.
        """
        if not self.workbook:
            raise ValueError("No workbook is loaded or created")
            
        ws = self.workbook[sheet_name] if sheet_name else self.workbook.active
        ws.cell(row=row, column=column).value = value
    
    def delete_sheet(self, sheet_name: str) -> None:
        """
        Delete a sheet from workbook.
        
        Args:
            sheet_name (str): Name of sheet to delete
        """
        if not self.workbook:
            raise ValueError("No workbook is loaded or created")
            
        if sheet_name in self.workbook.sheetnames:
            del self.workbook[sheet_name]
        else:
            raise ValueError(f"Sheet '{sheet_name}' does not exist")
    
    def create_sheet(self, sheet_name: str) -> openpyxl.worksheet.worksheet.Worksheet:
        """
        Create a new sheet in the workbook.
        
        Args:
            sheet_name (str): Name for the new sheet
            
        Returns:
            openpyxl Worksheet object
        """
        if not self.workbook:
            self.create_new_workbook()
            
        return self.workbook.create_sheet(sheet_name)

    def insert_image(self, image_path: str, sheet_name: str = None, cell: str = "A1") -> None:
        """
        Insert an image into a worksheet.
        
        Args:
            image_path (str): Path to the image file
            sheet_name (str, optional): Sheet name. Uses active sheet if None.
            cell (str): Cell reference for image position. Default "A1".
        """
        if not self.workbook:
            raise ValueError("No workbook is loaded or created")
            
        from openpyxl.drawing.image import Image
        
        ws = self.workbook[sheet_name] if sheet_name else self.workbook.active
        img = Image(image_path)
        ws.add_image(img, cell)
