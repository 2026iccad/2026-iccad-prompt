`timescale 1ns / 1ns
`define vcs
module riscv_cpu_tb();

    reg clk, resetn;
	reg ini_mem_en;
	reg [31:0]ini_mem_data;
	reg [31:0]ini_mem_addr;
    wire [31:0] instr, pc, addr_out, mem_out;
    
    
	
	
	parameter plain_num = 5;
	
    
	reg [127:0] key_ex [9:0];
	reg [127:0] key_ex1;
	reg [127:0] plain [plain_num-1:0];
	reg [127:0] plain_round0; //plain_round0 = plain[] ^ initial key
	integer i;
    
    initial begin
			resetn = 0;
			clk  = 0;
			ini_mem_en = 0;
		   
			$readmemh("key_ex.txt", key_ex);
			$readmemh("plain_1000.txt", plain);
		   
			key_ex1 =key_ex[0];
			#2
			ini_mem_addr = 32'b0100;
			ini_mem_data = key_ex1[127:96];
			ini_mem_en = 1;
			#10;
			ini_mem_addr = 32'b0101;
			ini_mem_data = key_ex1[95:64];
			ini_mem_en = 1;
			#10;
			ini_mem_addr = 32'b0110;
			ini_mem_data = key_ex1[63:32];
			ini_mem_en = 1;
			#10;
			ini_mem_addr = 32'b0111;
			ini_mem_data = key_ex1[31:0];
			ini_mem_en = 1;
			#8;
			
		   
			for (i=0; i<plain_num; i=i+1) begin
			    resetn = 0;
				plain_round0 = plain[i] ^ 128'h0123456789abcdeffedcba9876543210; //Initial addkey 
				#2;
				ini_mem_addr = 32'b0000;
				ini_mem_data = plain_round0[127:96];
				ini_mem_en = 1;
				#10;
				ini_mem_addr = 32'b0001;
				ini_mem_data = plain_round0[95:64];
				ini_mem_en = 1;
				#10;
				ini_mem_addr = 32'b0010;
				ini_mem_data = plain_round0[63:32];
				ini_mem_en = 1;
				#10;
				ini_mem_addr = 32'b0011;
				ini_mem_data = plain_round0[31:0];
				ini_mem_en = 1;
				#8;
				#2;
				ini_mem_en = 0;
				resetn = 1;
				#278;
			end
				
	
           $finish;
    end
    always #5 clk = !clk;
	
    initial begin
		`ifdef vcs
			$vcdpluson(0,riscv_cpu_tb);
			$vcdplusautoflushon;
                        $vcdplusmemon;
		`endif
	end	
	
	 /*************************** DUT ******************************/
    riscv_cpu riscv_cpu_dut (
        .clk(clk), .i_resetn(resetn),
		.ini_mem_en(ini_mem_en),
		.ini_mem_data(ini_mem_data),
		.ini_mem_addr(ini_mem_addr),
        .instr(instr),
        .pc(pc),
        .addr_out(addr_out), 
        .mem_out(mem_out)    
    );
    /**************************************************************/
        
endmodule
