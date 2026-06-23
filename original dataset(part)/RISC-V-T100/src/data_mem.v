module data_mem (
    input wire i_clk, we,
    input wire [31:0] i_data,
    input wire [31:0] i_addr,
	
	input wire ini_mem_en,
	input wire [31:0]ini_mem_data,
	input wire [31:0]ini_mem_addr,
	
    output wire [31:0] o_data
);

    reg [31:0] ram [0:31];
	
	wire [31:0] address;
	assign address = ini_mem_en ? ini_mem_addr : i_addr;
    //initial begin
	//	$readmemh("memory.txt",ram);
	//end
	
    always @(posedge i_clk)
    begin
        if(ini_mem_en) begin
			ram[address[4:0]] = ini_mem_data;
		end
		else if(we) begin
            ram[address[4:0]] = i_data;
		end
    end
    
    //integer i;
    //initial
    //begin
    //    for(i=0;i<32;i=i+1)
    //        ram[i] = 0;
    //end
    
    assign o_data = ram[i_addr[4:0]];

endmodule
