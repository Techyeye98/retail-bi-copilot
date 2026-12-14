# Power BI Dashboard Guide (AI-602)

Is folder me 3 files ready hai:
- `orders_for_powerbi.csv` : wahi data jo app use karta hai (9,994 rows, customer naam privacy ke liye hata diye)
- `measures.dax` : saare DAX formulas, bas copy-paste karne hai
- `copilot_theme.json` : dashboard ke colors (app jaise)

Final file yaha save karna: `powerbi/dashboard.pbix`. Total time ~1-1.5 ghanta.

## Step 1: Data load (5 min)
1. Power BI Desktop kholo, **Blank report**
2. **Home > Get data > Text/CSV** > `orders_for_powerbi.csv` choose karo > **Transform Data**
3. Power Query me: `order_date` aur `ship_date` column ka type **Date** karo (column header ke left icon pe click)
4. Query ka naam `orders` rakho (right side Query Settings > Name) > **Close & Apply**

## Step 2: Theme (1 min)
**View > Themes > Browse for themes** > `copilot_theme.json`

## Step 3: Date table + measures (10 min)
1. **Modeling > New table** > `measures.dax` se "Date table" wala code paste karo
2. Date table select karo > **Table tools > Mark as date table** > column `Date`
3. **Model view** (left side 3rd icon) me `Date[Date]` ko drag karke `orders[order_date]` pe chhodo (relationship 1 to many)
4. `orders` table select karo > **New measure** > har measure ek-ek karke paste karo (9 measures)
5. **New column** > `Discount Band` paste karo
6. Format: `Profit Margin %`, `Avg Discount %`, `YoY Sales %` select karke **Measure tools > %** pe click; `Total Sales`, `Total Profit`, `Sales LY` ko **$ Currency** karo

## Step 4: Page 1 "Executive Overview" (25 min)
| Visual | Kya daalna hai |
| --- | --- |
| 5 x **Card** (top row) | Total Sales, Total Profit, Profit Margin %, Total Orders, Customers |
| **Line chart** | X: `Date[Year-Month]`, Y: Total Sales aur Sales LY (title: "Monthly sales vs last year") |
| **Clustered bar** | Y: region, X: Total Sales aur Total Profit |
| **Donut** | Legend: category, Values: Total Sales |
| **Filled map** (ya Map) | Location: state, Color saturation: Total Profit (red = loss) |
| **3 Slicers** (left side) | `Date[Year]`, region, category (Format > Style: Dropdown) |

## Step 5: Page 2 "Products & Risk" (25 min)
| Visual | Kya daalna hai |
| --- | --- |
| **Matrix** | Rows: category > sub_category, Values: Total Sales, Total Profit, Profit Margin %. Profit pe **Conditional formatting > Background color** (red to green) |
| **Clustered column** | X: Discount Band, Y: Total Profit (title: "Profit by discount level") |
| **Scatter chart** | X: Avg Discount %, Y: Total Profit, Values/Details: sub_category |
| **Table** | product_name, Total Profit, Avg Discount %. Filter: Top N = 10 by Total Profit **Bottom** (sabse zyada loss wale) |
| **Card** | Loss Lines (kitni order lines loss me) |

Page 2 pe bhi Year aur Region slicer (Page 1 ka slicer copy karo > paste > **Sync slicers** pe "Yes").

## Step 6: Save aur export (5 min)
1. **File > Save as** > `powerbi/dashboard.pbix`
2. **File > Export > Export to PDF** > `powerbi/exports/dashboard.pdf`
3. (Optional) Dono pages ka screenshot (Win + Shift + S). Report aur PPT ki images `dashboard.pdf` se banti hain (`docs/build/assets/`), alag PNG zaroori nahi.

Ye exports Streamlit app aur report/PPT me use honge.

## Check karo (numbers app se match hone chahiye)
- Total Sales = $2,297,201 | Total Profit = $286,397 | Margin = 12.5% | Orders = 5,009 | Customers = 793
- Tables sub-category profit = -$17,725
- Texas state profit = -$25,729

## Viva ke liye
- "Power BI aur AI app dono same data source use karte hai, isliye numbers match hote hai."
- "Dashboard batata hai **kya** hua, AI agents batate hai **kyu** hua aur **aage kya** hoga."
